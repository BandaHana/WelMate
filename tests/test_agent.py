import json
import unittest
from unittest.mock import patch

import httpx
from openai import OpenAI

from tests.test_api import TestClient, app
from backend.modules.agent.service import MAX_TOOL_ROUNDS
from backend.services import llm


def model_response(body, *, message, deltas, finish='stop'):
    metadata = dict(id='mock-reply', model=body['model'], created=1)
    if not body['stream']:
        return httpx.Response(200, json=dict(
            **metadata, object='chat.completion',
            choices=[dict(index=0, message={'role': 'assistant', **message}, finish_reason=finish)],
        ))
    choices = [dict(index=0, delta=delta, finish_reason=None) for delta in deltas]
    choices.append(dict(index=0, delta={}, finish_reason=finish))
    chunks = [dict(**metadata, object='chat.completion.chunk', choices=[choice]) for choice in choices]
    events = ''.join(f'data: {json.dumps(chunk, ensure_ascii=False)}\n\n' for chunk in chunks)
    return httpx.Response(200, text=events + 'data: [DONE]\n\n', headers={'Content-Type': 'text/event-stream'})


def mock_sdk(respond):
    def create_client(**kwargs):
        return OpenAI(**kwargs, http_client=httpx.Client(transport=httpx.MockTransport(respond)))
    return patch.object(llm, 'OpenAI', side_effect=create_client)


class AgentTests(unittest.TestCase):
    def test_both_routes_execute_tools_and_keep_citation_numbers(self):
        base = dict(id='card-a', title='年利率', source='来源 A', text='年利率资料', kind='knowledge_card')
        added = dict(id='card-b', title='复利', source='来源 B', text='年复利资料', kind='knowledge_card')
        calls = [
            dict(id='lookup', type='function', function=dict(name='search_knowledge', arguments='{"query":"复利"}')),
            dict(id='calculate', type='function', function=dict(
                name='calculate_compound_growth', arguments='{"principal":10000,"annual_rate_percent":3,"years":10}',
            )),
        ]
        requests = []

        def respond(request):
            body = json.loads(request.content)
            requests.append(body)
            if body['messages'][-1]['role'] != 'tool':
                return model_response(body, finish='tool_calls', message=dict(
                    content=None, reasoning_content='内部推理', tool_calls=calls,
                ), deltas=[
                    {'reasoning_content': '内部'},
                    {'reasoning_content': '推理', 'tool_calls': [
                        dict(index=0, id='lookup', type='function', function=dict(name='search_', arguments='{"query":')),
                        dict(index=1, **calls[1]),
                    ]},
                    {'tool_calls': [dict(index=0, function=dict(name='knowledge', arguments='"复利"}'))]},
                ])
            reply = '按每年复利计算 [2]，期末金额为 13439.16 元。'
            return model_response(body, message={'content': reply}, deltas=[{'content': reply}])

        payload = {'message': '算一下十年后的金额', 'provider': 'kimi', 'api_key': 'mock-key',
                   'history': [{'role': 'assistant', 'content': '本金 10000 元，年利率 3%。'}]}
        with TestClient(app) as client, mock_sdk(respond):
            for suffix in ('', '/stream'):
                with self.subTest(suffix=suffix), patch(
                    'backend.modules.agent.service.retrieve', side_effect=[[base], [base, added]],
                ) as retrieve:
                    requests.clear()
                    response = client.post(f'/api/v1/chat/advice{suffix}', json=payload)
                    self.assertEqual(response.status_code, 200)
                    self.assertIn('13439.16', response.text)
                    self.assertNotIn('内部推理', response.text)
                    self.assertNotIn('mock-key', response.text)
                    self.assertEqual(retrieve.call_args.args, ('复利',))
                    if suffix:
                        events = [block.split('\n', 1) for block in response.text.strip().split('\n\n')]
                        self.assertEqual([event for event, _ in events], [
                            'event: sources', 'event: sources', 'event: delta', 'event: done',
                        ])
                        sources = [source for _, line in events[:2] for source in json.loads(line[6:])]
                    else:
                        self.assertFalse(response.json()['degraded'])
                        sources = response.json()['sources']
                    self.assertEqual([source['id'] for source in sources], ['card-a', 'card-b'])

                    initial, final = requests
                    self.assertEqual({tool['function']['name'] for tool in initial['tools']}, {
                        'search_knowledge', 'calculate_compound_growth',
                    })
                    self.assertEqual([message['role'] for message in initial['messages']], ['system', 'user'])
                    self.assertIn(payload['history'][0]['content'], initial['messages'][-1]['content'])
                    assistant, lookup, calculation = final['messages'][-3:]
                    self.assertEqual(assistant['tool_calls'], calls)
                    self.assertEqual(assistant['reasoning_content'], '内部推理')
                    self.assertEqual([lookup['tool_call_id'], calculation['tool_call_id']], ['lookup', 'calculate'])
                    documents = json.loads(lookup['content'])['documents']
                    self.assertEqual([(doc['id'], doc['number']) for doc in documents], [('card-a', 1), ('card-b', 2)])
                    self.assertEqual(json.loads(calculation['content'])['ending_balance'], '13439.16')

    def test_model_rejecting_tools_retries_with_plain_chat(self):
        tool_requests = []

        def respond(request):
            body = json.loads(request.content)
            tool_requests.append('tools' in body)
            if 'tools' in body:
                return httpx.Response(400, json={'error': {'message': 'Tool calling is not supported'}})
            return model_response(body, message={'content': '普通回答'}, deltas=[{'content': '普通回答'}])

        payload = {'message': '复利', 'api_key': 'mock-key'}
        with TestClient(app) as client, mock_sdk(respond):
            for suffix in ('', '/stream'):
                response = client.post(f'/api/v1/chat/advice{suffix}', json=payload)
                self.assertIn('普通回答', response.text)
                self.assertNotIn('暂不可用', response.text)
        self.assertEqual(tool_requests, [True, False, True, False])

    def test_invalid_tools_are_rejected_and_rounds_are_bounded(self):
        turn = llm.ToolTurn([
            llm.ToolCall('invalid', 'search_knowledge', '{"query":" "}'),
            llm.ToolCall('unlisted', 'unknown_function', '{}'),
            llm.ToolCall('bad-rate', 'calculate_compound_growth', '{"principal":100,"annual_rate_percent":-101,"years":1}'),
        ], None, None)
        with (
            TestClient(app) as client,
            patch.object(llm, 'complete', return_value=turn) as complete,
            patch('backend.modules.agent.service.retrieve', return_value=[]) as retrieve,
        ):
            result = client.post('/api/v1/chat/advice', json={'message': '复利'}).json()
        retrieve.assert_called_once()
        self.assertEqual(complete.call_count, MAX_TOOL_ROUNDS + 1)
        self.assertEqual(complete.call_args.kwargs['tool_choice'], 'none')
        tool_messages = complete.call_args.args[0][-3:]
        self.assertTrue(all('error' in json.loads(message['content']) for message in tool_messages))
        self.assertTrue(result['degraded'])

    def test_failure_after_lookup_keeps_new_sources(self):
        tool = llm.ToolCall('lookup', 'search_knowledge', '{"query":"复利"}')
        with (
            TestClient(app) as client,
            patch.object(llm, 'stream_completion', side_effect=[
                iter([llm.ToolTurn([tool], None, None)]), llm.ModelUnavailable('private error'),
            ]),
        ):
            response = client.post('/api/v1/chat/advice/stream', json={'message': 'zzzzqwertyuiop'})
        self.assertTrue(response.text.startswith('event: sources\ndata: []'))
        self.assertEqual(response.text.count('event: sources'), 2)
        self.assertIn('event: error', response.text)
        self.assertIn('知识库检索内容', response.text)
        self.assertIn('event: done', response.text)
        self.assertNotIn('private error', response.text)
