import unittest
from datetime import date
from unittest.mock import patch
from uuid import uuid4
from urllib.parse import urlsplit
import httpx
from streamlit.testing.v1 import AppTest
from tests.test_api import app, TestClient
from backend.modules.learning.topics import TOPICS
from frontend.config import api_url


class UITests(unittest.TestCase):
    def run_page(self, page, action=None):
        with patch.dict('os.environ', {
            'DEEPSEEK_API_KEY': '', 'ZHIPU_API_KEY': '', 'MOONSHOT_API_KEY': '',
            'DASHSCOPE_API_KEY': '', 'TUSHARE_TOKEN': '',
        }), TestClient(app) as c:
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
        learning = self.run_page(None)
        self.assertFalse(learning.error)
        self.assertFalse(learning.sidebar.get('page_link'))
        self.assertEqual([link.proto.label for link in learning.get('page_link')], [
            '基础理财认知', '进阶理财学习', '模拟案例判断', '理财决策辅助',
        ])
        self.assertFalse(self.run_page('views/02_进阶学习.py').error)

    def test_retest_opens_dialog_without_clearing_current_level(self):
        def action(at):
            next(b for b in at.button if b.label == '重新测试').click().run(timeout=15)
            at.run(timeout=15)
            self.assertTrue(any(b.label == '开始测试' for b in at.button))
            next(b for b in at.button if b.label == '暂不测试，先随便看看').click().run(timeout=15)
            self.assertNotIn('assess_retest_requested', at.session_state)
            at.run(timeout=15)
            self.assertFalse(any(b.label == '开始测试' for b in at.button))
            self.assertEqual(at.session_state['user_level'], 'L2')

            next(b for b in at.button if b.label == '重新测试').click().run(timeout=15)
            next(b for b in at.button if b.label == '开始测试').click().run(timeout=15)
            at.radio[0].set_value(at.radio[0].options[0]).run(timeout=15)
            next(b for b in at.button if b.label == '提交答案').click().run(timeout=15)
            self.assertEqual(at.session_state['assess_question_count'], 1)
            next(b for b in at.button if b.label == '下一题').click().run(timeout=15)
            self.assertIsNotNone(at.session_state['assess_current_question'])
            self.assertEqual(at.session_state['user_level'], 'L2')

        self.run_page(None, action)

    def test_video_save_and_link_to_knowledge(self):
        def action(at):
            next(b for b in at.button if b.label=='标记收藏').click().run(timeout=15)
            self.assertTrue(any(b.label=='取消收藏' for b in at.button))
            next(b for b in at.button if b.label=='复习知识').click().run(timeout=15)
            self.assertTrue(any(x.value=='基础理财认知' for x in at.title))
            self.assertTrue(at.session_state['chat_history'])
        self.run_page('views/02_进阶学习.py',action)

    def test_simulation_page_renders(self):
        self.assertFalse(self.run_page('views/03_模拟判断.py').error)

    def test_simulation_topic_from_knowledge(self):
        def action(at):
            field = next(t for t in at.text_input if t.label == '输入你感兴趣的理财知识点')
            field.set_value('保险的基本原理')
            at.button(key='FormSubmitter:kb_search_form-搜索知识').click().run(timeout=15)
            link = next(b for b in at.button if b.label == '相关案例' and b.key.endswith('_保险_case_theme'))
            at.session_state['case_difficulty_filter'] = 'L2.5'
            link.click().run(timeout=15)

            self.assertEqual(at.selectbox(key='case_theme_filter').value, '保险')
            self.assertEqual(at.selectbox(key='case_difficulty_filter').value, '全部')
            self.assertEqual(next(s for s in at.selectbox if s.label == '选择案例').value['difficulty'], 'L1')

        self.run_page(None, action)

    def test_simulation_empty_filter_resets_difficulty(self):
        def action(at):
            at.selectbox(key='case_theme_filter').select('保险').run(timeout=15)
            at.selectbox(key='case_difficulty_filter').select('L2.5').run(timeout=15)
            self.assertIn('这个主题与难度组合暂无案例，可调整筛选条件。', [message.value for message in at.info])
            next(b for b in at.button if b.label == '重置难度为全部').click().run(timeout=15)
            self.assertEqual(at.selectbox(key='case_theme_filter').value, '保险')
            self.assertEqual(at.selectbox(key='case_difficulty_filter').value, '全部')
            self.assertEqual(next(s for s in at.selectbox if s.label == '选择案例').value['theme'], '保险')

        self.run_page('views/03_模拟判断.py', action)

    def test_simulation_topic_from_video_selects_finance_case(self):
        def action(at):
            at.selectbox(key='video_shared_theme').select('财务').run(timeout=15)
            link = next(b for b in at.button if b.label == '相关案例' and b.key.endswith('_财务_case_theme'))
            link.click().run(timeout=15)

            self.assertEqual(at.selectbox(key='case_theme_filter').value, '财务')
            case = next(s for s in at.selectbox if s.label == '选择案例').value
            self.assertEqual(case['theme'], '财务')
            self.assertEqual(case['difficulty'], 'L2.5')

        self.run_page('views/02_进阶学习.py', action)

    def test_decision_page_renders(self):
        self.assertFalse(self.run_page('views/04_决策辅助.py').error)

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
                watch = next(tab for tab in at.tabs if tab.label == '关注列表')
                self.assertTrue(any('尚未配置' in x.value for x in watch.info))
                self.assertFalse(watch.metric)
                self.assertFalse(any(b.label == '带入手工指标核对' for b in at.button))
        self.run_page('views/04_决策辅助.py',action)

    def test_watchlist_quote_renders_inline_and_prefills_metrics(self):
        quote = dict(
            symbol='600519.SH', name='示例股票', source='Tushare Pro 日线（未复权）',
            source_url='https://tushare.pro/document/2?doc_id=27',
            as_of='2026-09-30', fetched_at='2026-09-30T10:00:00+00:00',
            status='daily_close', delivery='cache', message='这是所标日期的日线收盘资料。',
            price=100.5, change_pct=0.0, pe_ttm=12.5, pb=2.5,
        )

        def action(at):
            with patch('backend.modules.decision.market.get_quote', return_value=quote) as get_quote:
                next(t for t in at.text_input if t.label == '关注代码').set_value('600519')
                next(t for t in at.text_input if t.label == '关注名称').set_value('示例关注')
                next(b for b in at.button if b.label == '添加关注').click().run(timeout=15)
                next(b for b in at.button if b.label == '查看关注标的资料').click().run(timeout=15)
                get_quote.assert_called_once()

            self.assertEqual(at.session_state['stock_result'], quote)
            watch = next(tab for tab in at.tabs if tab.label == '关注列表')
            self.assertEqual(
                {metric.label: metric.value for metric in watch.metric},
                {'收盘价': '100.5', '涨跌幅': '+0.00%', '滚动市盈率（PE）': '12.5', '市净率（PB）': '2.5'},
            )
            captions = [caption.value for caption in watch.caption]
            self.assertIn(quote['message'], captions)
            self.assertIn('交易日期 2026-09-30 · 来源 Tushare Pro 日线（未复权） · 日线收盘 · 缓存', captions)
            self.assertIn(quote['source_url'], [link.proto.url for link in watch.get('link_button')])

            at.text_input(key='metric_symbol').set_value('000001.SZ')
            at.number_input(key='metric_roe').set_value(14.0)
            at.file_uploader(key='metrics_import_0').upload(
                'old.json', b'{"symbol":"000001.SZ","name":"Old","source":"Old","as_of":"2026-09-29"}',
                'application/json',
            )
            at.button(key='FormSubmitter:metrics_form-核对指标').click().run(timeout=15)
            self.assertEqual(at.session_state['metrics_result']['symbol'], '000001.SZ')

            at.button(key='quote_card_watchlist_prefill').click().run(timeout=15)
            self.assertEqual(at.session_state['decision_tab'], '手工指标核对')
            self.assertTrue(any('已带入日线收盘资料' in message.value for message in at.success))
            self.assertNotIn('metrics_result', at.session_state)
            self.assertIsNone(at.number_input(key='metric_roe').value)
            self.assertEqual(at.date_input(key='metric_as_of').value, date.fromisoformat(quote['as_of']))
            for field, key in [('symbol', 'metric_symbol'), ('name', 'manual_stock_name'), ('source', 'metric_source')]:
                self.assertEqual(at.text_input(key=key).value, quote[field])
            for field, key in [('price', 'metric_price'), ('change_pct', 'metric_change_pct'), ('pe_ttm', 'metric_pe')]:
                self.assertEqual(at.number_input(key=key).value, quote[field])

            at.button(key='FormSubmitter:metrics_form-核对指标').click().run(timeout=15)
            payload = at.session_state['metrics_payload']
            for field in ('symbol', 'name', 'source', 'as_of', 'price', 'change_pct'):
                self.assertEqual(payload[field], quote[field])
            self.assertEqual(payload['pe'], quote['pe_ttm'])
            at.button(key='metrics_财务_case_theme').click().run(timeout=15)
            self.assertEqual(at.selectbox(key='case_theme_filter').value, '财务')

        self.run_page('views/04_决策辅助.py', action)

    def test_knowledge_alias_form_returns_sourced_content(self):
        def action(at):
            next(t for t in at.text_input if t.label=='输入你感兴趣的理财知识点').set_value('利滚利')
            next(b for b in at.button if b.key=='FormSubmitter:kb_search_form-搜索知识').click().run(timeout=15)
            self.assertTrue(any('复利' in x.value for x in at.markdown))
            self.assertTrue(any('理论出处' in x.value for x in at.caption))
        self.run_page(None,action)

    def test_recommendation_reads_and_navigates_inline(self):
        def action(at):
            card_id = "INV-ch1-01"
            topic = httpx.get(f"{api_url('learning')}/cards/{card_id}").json()
            at.session_state["recommend_topics"] = [topic]
            reader_scope = f"recommend_{card_id}"

            def panel():
                return next(expander for expander in at.expander if expander.label.startswith(f"**{topic['title']}**"))

            def run_with_panel(expanded=True):
                # AppTest does not send stateful expander values with its widget events.
                widgets = at._tree.get_widget_states()
                widgets.widgets.add(id=panel().proto.id, bool_value=expanded)
                at._run(widgets, timeout=15)

            at.run(timeout=15)
            self.assertFalse(panel().markdown)
            run_with_panel()
            self.assertIn(topic["content"], [element.value for element in panel().markdown])
            self.assertEqual(at.session_state["last_read_card"]["card_id"], card_id)
            self.assertFalse(at.session_state["chat_history"])

            panel().button(key=f"learned_{reader_scope}").click()
            run_with_panel()
            self.assertIn("已学习", [element.value for element in panel().success])
            panel().button(key=f"next_card_{reader_scope}").click()
            run_with_panel()
            self.assertIn(f"## {topic['next_title']}", [element.value for element in panel().markdown])

            panel().button(key=f"quiz_toggle_{reader_scope}").click()
            run_with_panel()
            self.assertTrue(any(element.value.startswith("**答案：**") for element in panel().markdown))
            panel().button(key=f"prev_card_{reader_scope}").click()
            run_with_panel()
            self.assertIn("已学习", [element.value for element in panel().success])
            self.assertFalse(any(element.value.startswith("**答案：**") for element in panel().markdown))
            self.assertFalse(at.session_state["chat_history"])

            run_with_panel(expanded=False)
            self.assertFalse(panel().markdown)

        self.run_page(None, action)

    def test_knowledge_navigation_and_learned_card_review(self):
        def action(at):
            first_title = '实物资产与金融资产'
            next_title = '风险-收益权衡与有效市场'

            def click(label):
                next(button for button in at.button if button.label == label).click().run(timeout=15)

            def assert_card(card_id, title):
                self.assertEqual(at.session_state['chat_history'][-1][1]['id'], card_id)
                self.assertIn(f'## {title}', [element.value for element in at.markdown])

            next(field for field in at.text_input if field.label == '输入你感兴趣的理财知识点').set_value(first_title)
            at.button(key='FormSubmitter:kb_search_form-搜索知识').click().run(timeout=15)
            assert_card('INV-ch1-01', first_title)
            self.assertFalse(any(button.label.startswith('上一节：') for button in at.button))

            click('标记已学')
            self.assertIn('已学习', [element.value for element in at.success])
            self.assertFalse(any(button.label == '标记已学' for button in at.button))
            records = next(expander for expander in at.expander if expander.label == '我的学习记录')
            self.assertEqual(records.button[0].label, f'回看：{first_title}')
            self.assertRegex(records.caption[0].value, r'^L1 · \d{4}-\d{2}-\d{2}T\d{2}:\d{2}')

            del at.session_state['last_read_card']
            at.session_state['chat_history'] = []
            at.run(timeout=15)
            self.assertIn('最近已学', [element.value for element in at.caption])
            at.button(key='resume_knowledge_card').click().run(timeout=15)
            assert_card('INV-ch1-01', first_title)

            click(f'下一节：{next_title}')
            assert_card('INV-ch1-02', next_title)
            self.assertTrue(any(button.label == '标记已学' for button in at.button))
            click('显示答案和解析')
            self.assertTrue(any(element.value.startswith('**答案：**') for element in at.markdown))
            click(f'上一节：{first_title}')
            assert_card('INV-ch1-01', first_title)
            self.assertFalse(any(element.value.startswith('**答案：**') for element in at.markdown))

            click(f'下一节：{next_title}')
            click('显示答案和解析')
            click(f'回看：{first_title}')
            assert_card('INV-ch1-01', first_title)
            self.assertIn('已学习', [element.value for element in at.success])
            self.assertFalse(any(element.value.startswith('**答案：**') for element in at.markdown))

        self.run_page(None, action)

    def test_simulation_form_can_submit_after_selection(self):
        def action(at):
            button=next(b for b in at.button if b.label=='提交判断')
            self.assertFalse(button.disabled)
            at.radio[0].set_value({'key':'A','label':'资产价格下跌且短期用钱，可能被迫在不利时点卖出'})
            at.radio[1].set_value(at.radio[1].options[0])
            at.radio[2].set_value(at.radio[2].options[0])
            button.click().run(timeout=15)
            self.assertTrue(any('本次得分 10' in x.value for x in at.success))
            self.assertFalse(any(b.label == '提交判断' for b in at.button))
            practice_history = next(tab for tab in at.tabs if tab.label == '我的练习记录')
            self.assertEqual(practice_history.metric[0].value, '1')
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
            at.session_state['video_level_filter'] = 'L2'
            at.session_state['video_keyword'] = '旧关键词'
            at.button(key='report_财务_video_theme').click().run(timeout=15)
            topic = at.selectbox(key='video_shared_theme')
            self.assertEqual((topic.label, topic.value), ('学习主题', '财务'))
            self.assertEqual(topic.options, ['全部', *TOPICS])
            self.assertEqual(at.selectbox(key='video_level_filter').value, '全部')
            self.assertEqual(at.text_input(key='video_keyword').value, '')
            self.assertFalse(any(box.label == '关联知识主题' for box in at.selectbox))

        self.run_page('views/04_决策辅助.py', action)

    def test_video_search_matches_detail_tags(self):
        def action(at):
            at.selectbox(key='video_shared_theme').select('财务').run(timeout=15)
            at.selectbox(key='video_level_filter').select('全部').run(timeout=15)
            at.text_input(key='video_keyword').set_value('月光改善').run(timeout=15)
            self.assertEqual(at.selectbox(key='video_shared_theme').value, '财务')
            cards = [e for e in at.expander if e.label != '详情与延伸学习']
            self.assertEqual(len(cards), 1)
            self.assertTrue(cards[0].label.startswith('钱去哪了？学会记账'))
        self.run_page('views/02_进阶学习.py', action)

    def test_ai_form_displays_stream_reply_and_sources(self):
        def stream(url,payload,sources):
            sources.append(dict(id='INV-ch1-01', title='实物资产与金融资产', source='测试来源', kind='knowledge_card'))
            yield '复利回答 [1]'
        def action(at):
            with patch('frontend.api_client.stream_chat',side_effect=stream):
                toggle = at.button(key='ai_toggle')
                self.assertEqual((toggle.label, toggle.proto.type), ('AI 智能问答', 'primary'))
                toggle.click().run(timeout=15)
                self.assertTrue(any('还没有对话' in x.value for x in at.caption))
                self.assertFalse(at.chat_message)
                settings = next(expander for expander in at.expander if expander.label == '模型设置')
                self.assertEqual(settings.radio[0].value, 'deepseek')
                at.text_input(key='ai_question').set_value('复利')
                next(b for b in at.button if b.key=='FormSubmitter:ai_question_form-发送').click().run(timeout=15)
                answer = at.chat_message[-1]
                self.assertTrue(any('复利回答' in x.value for x in answer.markdown))
                sources = next(expander for expander in answer.expander if expander.label == '查看来源（1）')
                self.assertTrue(any('测试来源' in x.value for x in sources.caption))
                self.assertFalse(any('还没有对话' in x.value for x in at.caption))
                sources.button[0].click().run(timeout=15)
                self.assertFalse(at.session_state['ai_enabled'])
                self.assertEqual(at.session_state['chat_history'][-1][1]['id'], 'INV-ch1-01')
        self.run_page(None,action)

    def test_ai_provider_switch_keeps_history_and_key_separate(self):
        calls = []

        def stream(url, payload, sources):
            calls.append(payload)
            yield f"{payload['provider']} 模拟回答"

        def action(at):
            with patch('frontend.api_client.stream_chat', side_effect=stream):
                at.button(key='ai_toggle').click().run(timeout=15)
                self.assertEqual(at.radio(key='ai_provider').value, 'deepseek')

                at.radio(key='ai_provider').set_value('glm').run(timeout=15)
                at.text_input(key='ai_api_key_glm').set_value('test-only-glm-key')
                at.text_input(key='ai_question').set_value('什么是复利')
                at.button(key='FormSubmitter:ai_question_form-发送').click().run(timeout=15)
                self.assertEqual(calls[-1]['provider'], 'glm')
                self.assertEqual(calls[-1]['api_key'], 'test-only-glm-key')

                at.radio(key='ai_provider').set_value('qwen').run(timeout=15)
                self.assertFalse(any('glm 模拟回答' in item.value for item in at.markdown))
                self.assertTrue(any('通义千问 Qwen API Key' in item.value for item in at.info))
                self.assertEqual(at.text_input(key='ai_api_key_qwen').value, '')
                self.assertEqual(at.text_input(key='ai_question').value, '')
                at.text_input(key='ai_question').set_value('如何做风险管理')
                at.button(key='FormSubmitter:ai_question_form-发送').click().run(timeout=15)
                self.assertEqual(calls[-1]['provider'], 'qwen')
                self.assertEqual(calls[-1]['history'], [])
                self.assertNotIn('api_key', calls[-1])
                self.assertNotIn('reasoning_effort', calls[-1])
                self.assertIn('未引用本地知识库资料', [item.value for item in at.chat_message[-1].caption])

                at.radio(key='ai_provider').set_value('glm').run(timeout=15)
                self.assertTrue(any('glm 模拟回答' in item.value for item in at.markdown))
                self.assertEqual(at.text_input(key='ai_api_key_glm').value, 'test-only-glm-key')

        self.run_page(None, action)

    def test_ai_model_switch_prompts_for_key_and_sends_selected_model(self):
        def stream(url, payload, sources):
            yield f"{payload['model']} 模拟回答"

        def action(at):
            with patch('frontend.api_client.stream_chat', side_effect=stream) as chat:
                at.button(key='ai_toggle').click().run(timeout=15)
                model = at.radio(key='ai_model_deepseek')
                self.assertIn('deepseek-flash', model.options)
                self.assertIn('deepseek-v4-pro', model.options)
                at.text_input(key='ai_api_key').set_value('deepseek-test-key').run(timeout=15)

                at.radio(key='ai_model_deepseek').set_value('deepseek-v4-pro').run(timeout=15)
                self.assertTrue(any('deepseek-v4-pro' in item.value and 'API Key' in item.value for item in at.info))
                self.assertEqual(at.text_input(key='ai_api_key').value, 'deepseek-test-key')

                at.text_input(key='ai_api_key').set_value('deepseek-pro-test-key').run(timeout=15)
                at.text_input(key='ai_question').set_value('什么是复利')
                at.button(key='FormSubmitter:ai_question_form-发送').click().run(timeout=15)
                payload = chat.call_args.args[1]
                self.assertEqual(payload['model'], 'deepseek-v4-pro')
                self.assertEqual(payload['api_key'], 'deepseek-pro-test-key')

                at.radio(key='ai_provider').set_value('glm').run(timeout=15)
                at.radio(key='ai_provider').set_value('deepseek').run(timeout=15)
                self.assertEqual(at.radio(key='ai_model_deepseek').value, 'deepseek-v4-pro')

        self.run_page(None, action)
