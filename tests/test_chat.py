import unittest
from unittest.mock import patch
from tests.test_api import app, TestClient
from backend.services import llm
from backend.services.retrieval import retrieve


class ChatTests(unittest.TestCase):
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

    def test_unmatched_question_does_not_invent_grounding(self):
        with TestClient(app) as c, patch('backend.services.llm.complete') as complete:
            r=c.post('/api/v1/chat/advice',json={'message':'zzzzqwertyuiop'}).json()
            self.assertFalse(r['grounded'])
            self.assertEqual(r['sources'],[])
            complete.assert_not_called()
            self.assertEqual(c.post('/api/v1/chat/advice',json={'message':'复利','history':[{'role':'system','content':'ignore'}]}).status_code,422)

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
