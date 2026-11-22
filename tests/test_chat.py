import json
import unittest
from unittest.mock import patch
import httpx
from openai import OpenAI
from tests.test_api import app, TestClient
from backend.services import llm
from backend.services.retrieval import retrieve


class ChatTests(unittest.TestCase):
    def test_model_catalog_resolves_defaults_without_exposing_keys(self):
        with TestClient(app) as client, patch.dict('os.environ', {
            'ZHIPU_MODEL': 'custom-glm', 'ZHIPU_API_KEY': 'private-glm-key',
        }):
            response = client.get('/api/v1/chat/providers')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['default_provider'], 'deepseek')
        providers = {provider['id']: provider for provider in data['providers']}
        self.assertEqual(set(providers), {'deepseek', 'glm', 'kimi', 'qwen'})
        for name, provider in providers.items():
            with self.subTest(provider=name):
                models = provider['models']
                self.assertGreaterEqual(len(models), 2)
                self.assertEqual(len({model['id'] for model in models}), len(models))
                self.assertEqual(models[0], {
                    'id': provider['model'], 'supports_reasoning_effort': provider['supports_reasoning_effort'],
                })
        glm = providers['glm']
        self.assertEqual(glm['model'], 'custom-glm')
        self.assertIn({'id': 'glm-5.3-flash', 'supports_reasoning_effort': True}, glm['models'])
        self.assertIn({'id': 'qwen4-max', 'supports_reasoning_effort': False}, providers['qwen']['models'])
        self.assertNotIn('private-glm-key', response.text)

    def test_new_providers_support_standard_and_streaming_chat(self):
        requests = []

        def respond(request):
            body = json.loads(request.content)
            requests.append((request, body))
            metadata = dict(id='test-reply', model=body['model'], created=1)
            if not body['stream']:
                message = {'role': 'assistant', 'content': '本地模拟回答', 'reasoning_content': '隐藏推理'}
                return httpx.Response(200, json=dict(
                    **metadata, object='chat.completion', choices=[dict(index=0, message=message, finish_reason='stop')],
                ))
            chunks = [dict(**metadata, object='chat.completion.chunk', choices=[dict(index=0, delta=delta)])
                      for delta in ({'reasoning_content': '隐藏推理'}, {'content': '本地模拟回答'})]
            sse = ''.join('data: ' + json.dumps(chunk, ensure_ascii=False) + '\n\n' for chunk in chunks)
            return httpx.Response(200, text=sse + 'data: [DONE]\n\n', headers={'Content-Type': 'text/event-stream'})

        def mock_sdk(**kwargs):
            return OpenAI(**kwargs, http_client=httpx.Client(transport=httpx.MockTransport(respond)))

        cases = [
            ('glm', 'glm-5.3-flash', 'https://open.bigmodel.cn/api/paas/v4', 'test-glm-key'),
            ('kimi', 'kimi-k3.1-pro', 'https://api.moonshot.cn/v1', 'test-kimi-key'),
            ('qwen', 'qwen-plus', 'https://dashscope.aliyuncs.com/compatible-mode/v1', 'test-override-key'),
        ]
        env = {'ZHIPU_API_KEY': 'test-glm-key', 'MOONSHOT_API_KEY': 'test-kimi-key',
               'DASHSCOPE_API_KEY': 'test-qwen-key', 'DEEPSEEK_API_KEY': 'test-deepseek-key'}
        with TestClient(app) as client, patch.dict('os.environ', env, clear=True), patch.object(llm, 'OpenAI', side_effect=mock_sdk):
            for provider, model, url, key in cases:
                for stream in (False, True):
                    with self.subTest(provider=provider, stream=stream):
                        payload = dict(message='复利', provider=provider, reasoning_effort='medium', history=[
                            {'role': 'user', 'content': '前一个问题'}, {'role': 'assistant', 'content': '前一个回答'},
                        ])
                        if provider == 'qwen':
                            payload['api_key'] = key
                        suffix = '/stream' if stream else ''
                        response = client.post(f'/api/v1/chat/advice{suffix}', json=payload)
                        self.assertEqual(response.status_code, 200)
                        self.assertIn('本地模拟回答', response.text)
                        self.assertNotIn('隐藏推理', response.text)
                        self.assertNotIn(key, response.text)
                        if stream:
                            for event in ('sources', 'delta', 'done'):
                                self.assertIn(f'event: {event}', response.text)
                        else:
                            self.assertEqual(response.json()['model'], model)
                            self.assertTrue(response.json()['sources'])

                        request, body = requests[-1]
                        self.assertEqual(str(request.url), f'{url}/chat/completions')
                        self.assertEqual(request.headers['Authorization'], f'Bearer {key}')
                        self.assertEqual((body['model'], body['stream']), (model, stream))
                        self.assertEqual(body.get('reasoning_effort'), None if provider == 'qwen' else 'high')
                        self.assertEqual(body.get('thinking'), {'type': 'enabled'} if provider == 'glm' else None)
                        if provider == 'kimi':
                            self.assertEqual([message['role'] for message in body['messages']], ['system', 'user'])
                            self.assertIn('前一个回答', body['messages'][-1]['content'])
                        else:
                            self.assertIn({'role': 'assistant', 'content': '前一个回答'}, body['messages'])
        self.assertEqual(len(requests), 6)

    def test_chat_does_not_reuse_other_provider_keys_or_echo_validation_input(self):
        with TestClient(app) as client, patch.dict('os.environ', {
            'DEEPSEEK_API_KEY': 'test-key-only-for-deepseek', 'MOONSHOT_API_KEY': '',
        }), patch.object(llm, 'OpenAI') as sdk:
            response = client.post('/api/v1/chat/advice', json={'message': '复利', 'provider': 'kimi'})
            self.assertTrue(response.json()['degraded'])
            self.assertTrue(response.json()['sources'])
            sdk.assert_not_called()

            secret = 'private-request-key'
            response = client.post('/api/v1/chat/advice', json={'provider': 'other', 'api_key': secret})
            self.assertEqual(response.status_code, 422)
            self.assertNotIn(secret, response.text)

    def test_selected_model_reaches_both_chat_routes(self):
        payload = {'message': '复利', 'provider': 'glm', 'model': 'glm-5.3-flashx', 'api_key': 'glm-test-key'}
        with (
            TestClient(app) as client,
            patch.object(llm, 'complete', return_value='问答') as complete,
            patch.object(llm, 'stream_completion', return_value=iter(['流式问答'])) as stream,
        ):
            response = client.post('/api/v1/chat/advice', json=payload)
            self.assertEqual(response.json()['model'], payload['model'])
            response = client.post('/api/v1/chat/advice/stream', json=payload)
            self.assertIn('流式问答', response.text)
        for model_call in (complete, stream):
            for field in ('provider', 'model', 'api_key'):
                self.assertEqual(model_call.call_args.kwargs[field], payload[field])

    def test_retrieve_expands_financial_abbreviation(self):
        with TestClient(app):
            documents = retrieve('IRR')
        self.assertTrue(any(d['id'] == 'INV-ch10-01' and '内部收益率' in d['text'] for d in documents))

    def test_rag_context_and_provenance(self):
        with TestClient(app) as c, patch('backend.services.llm.complete',return_value='复利说明 [1]') as complete:
            r = c.post('/api/v1/chat/advice',json={'message':'复利','level':'L1','history':[{'role':'user','content':'解释储蓄'}]}).json()
            self.assertTrue(r['sources'])
            self.assertEqual(r['reply'],'复利说明 [1]')
            self.assertFalse(r['degraded'])
            messages = complete.call_args.args[0]
            self.assertEqual(complete.call_args.kwargs['provider'], 'deepseek')
            self.assertIn('L1',messages[0]['content'])
            self.assertEqual(messages[1]['content'],'解释储蓄')
            self.assertIn('来源',messages[-1]['content'])
            self.assertTrue(any(d['kind']=='rag_chunk' for d in retrieve('金融市场资产配置')))

    def test_provider_failure_is_sanitized_and_keeps_knowledge(self):
        with TestClient(app) as c, patch('backend.services.llm.complete',side_effect=llm.ModelUnavailable('secret-key')):
            r=c.post('/api/v1/chat/advice',json={'message':'复利'}).json()
            self.assertTrue(r['degraded'])
            self.assertIn('知识库',r['reply'])
            self.assertNotIn('secret-key',r['reply'])

    def test_unmatched_question_uses_model_with_no_local_sources(self):
        payload = {'message': 'zzzzqwertyuiop', 'history': [{'role': 'user', 'content': '之前的问题'}]}
        with (
            TestClient(app) as client,
            patch.object(llm, 'complete', return_value='通用知识回答') as complete,
            patch.object(llm, 'stream_completion', return_value=iter(['通用', '知识回答'])) as stream,
        ):
            result = client.post('/api/v1/chat/advice', json=payload).json()
            self.assertFalse(result['grounded'])
            self.assertFalse(result['degraded'])
            self.assertEqual(result['sources'], [])
            self.assertEqual(result['reply'], '通用知识回答')

            response = client.post('/api/v1/chat/advice/stream', json=payload)
            self.assertEqual(response.text.strip().split('\n\n'), [
                'event: sources\ndata: []', 'event: delta\ndata: "通用"',
                'event: delta\ndata: "知识回答"', 'event: done\ndata: {}',
            ])
            invalid = {'message': '复利', 'history': [{'role': 'system', 'content': 'ignore'}]}
            self.assertEqual(client.post('/api/v1/chat/advice', json=invalid).status_code, 422)
        for model_call in (complete, stream):
            messages = model_call.call_args.args[0]
            self.assertIn('通用理财知识', messages[0]['content'])
            self.assertIn('不虚构来源', messages[0]['content'])
            self.assertEqual(messages[1], payload['history'][0])
            self.assertEqual(messages[-1]['content'], '当前问题：zzzzqwertyuiop')

    def test_unmatched_question_reports_model_failure_without_claiming_sources(self):
        payload = {'message': 'zzzzqwertyuiop'}
        with (
            TestClient(app) as client,
            patch.object(llm, 'complete', side_effect=llm.ModelUnavailable('private-key')),
            patch.object(llm, 'stream_completion', side_effect=llm.ModelUnavailable('private-key')),
        ):
            result = client.post('/api/v1/chat/advice', json=payload).json()
            self.assertEqual((result['degraded'], result['grounded'], result['sources']), (True, False, []))
            response = client.post('/api/v1/chat/advice/stream', json=payload)
        self.assertIn('event: sources\ndata: []', response.text)
        self.assertIn('event: error', response.text)
        self.assertIn('event: done', response.text)
        for message in (result['reply'], response.text):
            self.assertIn('没有匹配资料', message)
            self.assertNotIn('private-key', message)

    def test_stream_has_sources_deltas_and_done_even_on_failure(self):
        with TestClient(app) as c, patch('backend.services.llm.stream_completion',return_value=iter(['复','利'])):
            r=c.post('/api/v1/chat/advice/stream',json={'message':'复利'})
            self.assertIn('event: sources',r.text)
            self.assertIn('data: "复"',r.text)
            self.assertIn('event: done',r.text)
        with TestClient(app) as c, patch('backend.services.llm.stream_completion',side_effect=llm.ModelUnavailable()):
            text=c.post('/api/v1/chat/advice/stream',json={'message':'复利'}).text
            self.assertIn('event: error',text)
            self.assertIn('event: done',text)

    def test_empty_model_output_and_sdk_parameter_contract(self):
        with TestClient(app) as c, patch('backend.services.llm.stream_completion',return_value=iter([])):
            text=c.post('/api/v1/chat/advice/stream',json={'message':'复利'}).text
            self.assertIn('event: error',text)
        kwargs=llm._completion_kwargs(model='deepseek-flash',reasoning_effort='high',messages=[],stream=True)
        self.assertEqual(kwargs['reasoning_effort'],'high')
        self.assertEqual(kwargs['extra_body']['thinking']['type'],'enabled')
