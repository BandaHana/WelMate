import unittest
from uuid import uuid4
from tests.test_api import app, TestClient
from backend.modules.learning.recommendation import select_cards


class LearningTests(unittest.TestCase):
    def test_exact_level_and_nearby_fallback(self):
        cards = [dict(id=str(i), difficulty=d, module_theme='基金') for i, d in enumerate(['L1','L1.5','L2','L2.5','L3'])]
        for level in ('L1','L2','L3'):
            self.assertEqual(select_cards(cards, 1, level)[0]['difficulty'], level)
        result = select_cards(cards, 3, 'L1.5')
        self.assertEqual(result[0]['difficulty'], 'L1.5')
        self.assertEqual({r['difficulty'] for r in result}, {'L1','L1.5','L2'})
        self.assertEqual(select_cards(cards, 3, 'L1', theme='债券'), [])

    def test_seen_and_learned_cards_are_deprioritized(self):
        cards = [dict(id=str(i), difficulty='L2') for i in range(4)]
        self.assertEqual({c['id'] for c in select_cards(cards, 2, 'L2', exclude_ids=['0'], learned_ids=['1'])}, {'2','3'})

    def test_progress_isolated_idempotent_and_persistent(self):
        a, b = {'X-Learner-Id':str(uuid4())}, {'X-Learner-Id':str(uuid4())}
        with TestClient(app) as c:
            self.assertEqual(c.get('/api/v1/learning/progress').status_code, 422)
            r = c.get('/api/v1/learning/recommend?level=L1', headers=a).json()
            self.assertTrue(all(t['difficulty']=='L1' for t in r['topics']))
            card = r['topics'][0]['id']
            for _ in range(2):
                self.assertEqual(c.put(f'/api/v1/learning/progress/{card}',headers=a).status_code,200)
            self.assertEqual(c.get('/api/v1/learning/progress',headers=a).json()['total'],1)
            self.assertEqual(c.get('/api/v1/learning/progress',headers=b).json()['total'],0)
            self.assertEqual(c.get('/api/v1/learning/recommend?level=bad',headers=a).status_code,422)
        with TestClient(app) as c:
            self.assertEqual(c.get('/api/v1/learning/progress',headers=a).json()['records'][0]['card_id'],card)
