import json
import unittest
from collections import Counter
from pathlib import Path
from tests.test_api import app, TestClient
from backend.modules.assessment.questions import load_questions
from backend.modules.assessment.supplemental import questions


class ContentTests(unittest.TestCase):
    def test_sparse_levels_unique_questions_and_card_references(self):
        loaded=load_questions()
        counts=Counter(q['difficulty'] for q in loaded)
        self.assertGreaterEqual(counts['L1.5'],10);self.assertGreaterEqual(counts['L3'],10)
        self.assertEqual(len(loaded),len({q['id'] for q in loaded}))
        cards={json.loads(line)['id'] for line in Path('backend/modules/learning/knowledge_base/all_knowledge_base.jsonl').read_text().splitlines()}
        for q in questions():
            self.assertIn(q['source_card_id'],cards)
            self.assertIn(q['correct_letter'],[o['letter'] for o in q['options']])

    def test_alias_search_and_unmatched_suggestions(self):
        with TestClient(app) as c:
            result=c.get('/api/v1/learning/search',params={'keyword':'利滚利'}).json()
            self.assertTrue(any('复利' in r['title'] for r in result['results']))
            unknown=c.get('/api/v1/learning/search',params={'keyword':'火星火箭飞行'}).json()
            self.assertEqual(unknown['results'],[]);self.assertTrue(unknown['suggestions'])

    def test_report_numbers_are_exact_not_generated(self):
        content='2025年营业收入1,234.5万元，同比增长15%。利润下降3个百分点，现金流为−20万元。'
        with TestClient(app) as c:
            result=c.post('/api/v1/decision/analyze-report',json={'content':content}).json()
            texts=[r['text'] for r in result['numbers']]
            for expected in ('2025年','1,234.5万元','15%','3个百分点','−20万元'):self.assertIn(expected,texts)
            for number in result['numbers']:
                self.assertEqual(content[number['start']:number['end']],number['text'])
