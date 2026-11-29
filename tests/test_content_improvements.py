import json
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch
from tests.test_api import app, TestClient
from backend.modules.assessment.questions import load_questions
from backend.modules.assessment.supplemental import questions
from backend.modules.learning import knowledge
from backend.services.lexical import tokens


class ContentTests(unittest.TestCase):
    def test_sparse_levels_unique_questions_and_card_references(self):
        loaded=load_questions()
        counts=Counter(q['difficulty'] for q in loaded)
        self.assertGreaterEqual(counts['L1.5'],10);self.assertGreaterEqual(counts['L3'],10)
        self.assertEqual(len(loaded),len({q['id'] for q in loaded}))
        cards={json.loads(line)['id'] for line in Path('backend/modules/learning/knowledge_base/all_knowledge_base.jsonl').read_text(encoding="utf-8").splitlines()}
        for q in questions():
            self.assertIn(q['source_card_id'],cards)
            self.assertIn(q['correct_letter'],[o['letter'] for o in q['options']])

    def test_alias_search_and_unmatched_suggestions(self):
        with TestClient(app) as c:
            result=c.get('/api/v1/learning/search',params={'keyword':'利滚利'}).json()
            self.assertTrue(any('复利' in r['title'] for r in result['results']))
            unknown=c.get('/api/v1/learning/search',params={'keyword':'火星火箭飞行'}).json()
            self.assertEqual(unknown['results'],[]);self.assertTrue(unknown['suggestions'])

    def test_financial_aliases_match_words_and_chinese_substrings(self):
        self.assertEqual(tokens('xLPR LPR2 xCPI CPI2026'), {'xlpr', 'lpr2', 'xcpi', 'cpi2026'})
        cases = {
            '房贷LPR': '贷款市场报价利率',
            '看CPI': '居民消费价格指数',
            'GDP': '国内生产总值',
            'IRR': '内部收益率',
            'REITs': '不动产投资信托基金',
            'QDII': '合格境内机构投资者',
            '基金最大回撤是多少': '回撤 风险',
            '怎么做逆回购': '国债逆回购',
            '股票破净': '市净率',
            '怎么打新': '新股申购',
        }
        for keyword, term in cases.items():
            with self.subTest(keyword=keyword):
                self.assertTrue(tokens(term) <= tokens(keyword))

    def test_financial_synonyms_recall_standard_terms_in_cards_and_qa(self):
        cases = {
            'LPR': ('INV-ch10-01', '贷款市场报价利率'),
            'CPI': ('QA-GRLC-19', '居民消费价格指数'),
            '逆回购': ('INV-ch5-03', '国债逆回购'),
            'IRR': ('INV-ch10-01', '内部收益率'),
            '破净': ('INV-ch14-01', '市净率'),
        }
        with TestClient(app) as client:
            for keyword, (card_id, term) in cases.items():
                with self.subTest(keyword=keyword):
                    response = client.get('/api/v1/learning/search', params={'keyword': keyword})
                    self.assertEqual(response.status_code, 200)
                    results = {item['id']: item['content'] for item in response.json()['results']}
                    self.assertIn(card_id, results)
                    self.assertIn(term, results[card_id])

    def test_knowledge_search_loads_each_table_once(self):
        with (
            TestClient(app) as client,
            patch.object(knowledge, 'get_cards', wraps=knowledge.get_cards) as load_cards,
            patch.object(knowledge, 'get_qa_pairs', wraps=knowledge.get_qa_pairs) as load_qa_pairs,
        ):
            response = client.get('/api/v1/learning/search', params={'keyword': 'LPR'})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json()['results'])
            load_cards.assert_called_once_with()
            load_qa_pairs.assert_called_once_with()

    def test_report_numbers_are_exact_not_generated(self):
        content='2025年营业收入1,234.5万元，同比增长15%。利润下降3个百分点，现金流为−20万元。'
        with TestClient(app) as c:
            result=c.post('/api/v1/decision/analyze-report',json={'content':content}).json()
            texts=[r['text'] for r in result['numbers']]
            for expected in ('2025年','1,234.5万元','15%','3个百分点','−20万元'):self.assertIn(expected,texts)
            for number in result['numbers']:
                self.assertEqual(content[number['start']:number['end']],number['text'])
