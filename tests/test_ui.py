import unittest
from unittest.mock import patch
from uuid import uuid4
from urllib.parse import urlsplit
from streamlit.testing.v1 import AppTest
from tests.test_api import app, TestClient


class UITests(unittest.TestCase):
    def run_page(self, page, action=None):
        with TestClient(app) as c:
            def get(url, **kwargs):
                kwargs.pop('timeout', None)
                parts = urlsplit(url)
                return c.get(parts.path + ('?' + parts.query if parts.query else ''), **kwargs)
            def post(url, **kwargs):
                kwargs.pop('timeout', None)
                return c.post(urlsplit(url).path, **kwargs)
            def put(url, **kwargs):
                kwargs.pop('timeout', None)
                return c.put(urlsplit(url).path, **kwargs)
            def delete(url, **kwargs):
                kwargs.pop('timeout', None)
                return c.delete(urlsplit(url).path, **kwargs)
            at = AppTest.from_file('frontend/app.py')
            at.session_state['learner_id'] = str(uuid4())
            at.session_state['user_level'] = 'L2'
            with patch('httpx.get', side_effect=get), patch('httpx.post', side_effect=post), patch('httpx.put', side_effect=put), patch('httpx.delete', side_effect=delete):
                at.run(timeout=15)
                if page:
                    at.switch_page(page).run(timeout=15)
                if action:
                    action(at)
                self.assertEqual(len(at.exception), 0, str(at.exception))
            return at

    def test_learning_and_video_pages_render(self):
        self.run_page(None)
        self.run_page('views/02_进阶学习.py')

    def test_video_save_and_link_to_knowledge(self):
        def action(at):
            next(b for b in at.button if b.label=='标记收藏').click().run(timeout=15)
            self.assertTrue(any(b.label=='取消收藏' for b in at.button))
            next(b for b in at.button if b.label=='复习知识').click().run(timeout=15)
            self.assertTrue(any(x.value=='基础理财认知' for x in at.title))
            self.assertTrue(at.session_state['chat_history'])
        self.run_page('views/02_进阶学习.py',action)

    def test_simulation_page_renders(self):
        self.run_page('views/03_模拟判断.py')

    def test_decision_page_renders(self):
        self.run_page('views/04_决策辅助.py')

    def test_watchlist_form_saves_without_external_calls(self):
        def action(at):
            with patch('backend.modules.decision.market.api_request') as external:
                next(t for t in at.text_input if t.label=='关注代码').set_value('600519')
                next(t for t in at.text_input if t.label=='关注名称').set_value('本地关注')
                next(b for b in at.button if b.label=='添加关注').click().run(timeout=15)
                self.assertTrue(any(s.label=='选择关注标的' for s in at.selectbox))
                external.assert_not_called()
                from backend.modules.decision.market import DataUnavailable
                external.side_effect=DataUnavailable('not_configured','尚未配置 TUSHARE_TOKEN')
                next(b for b in at.button if b.label=='查看关注标的资料').click().run(timeout=15)
                self.assertEqual(at.session_state['stock_result']['symbol'],'600519.SH')
                self.assertTrue(any('尚未配置' in x.value for x in at.info))
        self.run_page('views/04_决策辅助.py',action)

    def test_knowledge_alias_form_returns_sourced_content(self):
        def action(at):
            next(t for t in at.text_input if t.label=='输入你感兴趣的理财知识点').set_value('利滚利')
            next(b for b in at.button if b.key=='FormSubmitter:kb_search_form-发送').click().run(timeout=15)
            self.assertTrue(any('复利' in x.value for x in at.markdown))
            self.assertTrue(any('理论出处' in x.value for x in at.caption))
        self.run_page(None,action)

    def test_simulation_form_can_submit_after_selection(self):
        def action(at):
            button=next(b for b in at.button if b.label=='提交判断')
            self.assertFalse(button.disabled)
            at.radio[0].set_value({'key':'A','label':'资产价格下跌且短期用钱，可能被迫在不利时点卖出'})
            at.radio[1].set_value(at.radio[1].options[0])
            at.radio[2].set_value(at.radio[2].options[0])
            button.click().run(timeout=15)
            self.assertTrue(any('本次得分 10' in x.value for x in at.success))
            self.assertEqual(at.metric[0].value,'1')
            next(b for b in at.button if b.label=='查看记录解析').click().run(timeout=15)
            self.assertGreaterEqual(sum('参考选择：' in x.value for x in at.markdown),6)
            self.assertTrue(any(x.label=='作答时的资料' for x in at.expander))
        self.run_page('views/03_模拟判断.py',action)

    def test_report_form_shows_input_evidence(self):
        def action(at):
            at.text_area[0].set_value('公司营业收入增长15%。毛利率下降，存在竞争风险。经营现金流改善。')
            next(b for b in at.button if b.label=='解析研报').click().run(timeout=15)
            self.assertTrue(any('营业收入增长15%' in x.value for x in at.markdown))
            self.assertEqual(len(at.error),0)
        self.run_page('views/04_决策辅助.py',action)

    def test_ai_form_displays_stream_reply_and_sources(self):
        def stream(url,payload,sources):
            sources.append(dict(id='card',title='复利',source='测试来源'))
            yield '复利回答 [1]'
        def action(at):
            with patch('frontend.api_client.stream_chat',side_effect=stream):
                next(b for b in at.button if b.label=='使用 AI 问答').click().run(timeout=15)
                next(t for t in at.text_input if t.key=='ai_question_0').set_value('复利')
                next(b for b in at.button if b.key=='FormSubmitter:ai_question_form-发送').click().run(timeout=15)
                self.assertTrue(any('复利回答' in x.value for x in at.markdown))
                self.assertTrue(any('测试来源' in x.value for x in at.caption))
        self.run_page(None,action)
