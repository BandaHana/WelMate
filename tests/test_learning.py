import unittest
from uuid import uuid4
from tests.test_api import app, TestClient
from backend.database import SessionLocal
from backend.models import LearningProgress
from backend.modules.learning.knowledge import render_card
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

    def test_card_lookup_by_id_returns_neighbor_ids_and_titles(self):
        with TestClient(app) as client:
            response = client.get('/api/v1/learning/cards/INV-ch1-02')
            self.assertEqual(response.status_code, 200)
            card = response.json()
            self.assertEqual(card['id'], 'INV-ch1-02')
            self.assertEqual(card['title'], '风险-收益权衡与有效市场')
            self.assertEqual(card['prev_id'], 'INV-ch1-01')
            self.assertEqual(card['prev_title'], '实物资产与金融资产')
            self.assertEqual(card['next_id'], 'INV-ch5-01')
            self.assertEqual(card['next_title'], '风险、收益与资产配置')

            first = client.get(f"/api/v1/learning/cards/{card['prev_id']}").json()
            self.assertEqual((first['prev_id'], first['prev_title']), ('', ''))
            self.assertEqual((first['next_id'], first['next_title']), (card['id'], card['title']))
            self.assertEqual(client.get('/api/v1/learning/cards/QA-301').status_code, 404)
            self.assertEqual(client.get('/api/v1/learning/cards/missing-card').status_code, 404)

            result = client.get('/api/v1/learning/search', params={'keyword': card['title']}).json()['results'][0]
            for field in ('prev_id', 'prev_title', 'next_id', 'next_title'):
                self.assertEqual(result[field], card[field])

    def test_navigation_defaults_for_old_records_and_qa(self):
        fields = ('prev_id', 'prev_title', 'next_id', 'next_title')
        for field in fields:
            self.assertEqual(render_card({'id': 'old-card'})[field], '')
        with TestClient(app) as client:
            response = client.post('/api/v1/learning/chat', json={'message': '什么是 CAPM 和贝塔系数？'})
            self.assertEqual(response.status_code, 200)
            qa = response.json()
            self.assertEqual(qa['id'], 'QA-304')
            for field in fields:
                self.assertEqual(qa[field], '')

    def test_progress_isolated_idempotent_and_persistent(self):
        a, b = {'X-Learner-Id':str(uuid4())}, {'X-Learner-Id':str(uuid4())}
        with TestClient(app) as c:
            self.assertEqual(c.get('/api/v1/learning/progress').status_code, 422)
            r = c.get('/api/v1/learning/recommend?level=L1', headers=a).json()
            self.assertTrue(all(t['difficulty']=='L1' for t in r['topics']))
            topic = r['topics'][0]
            card = topic['id']
            for _ in range(2):
                self.assertEqual(c.put(f'/api/v1/learning/progress/{card}',headers=a).status_code,200)
            self.assertEqual(c.get('/api/v1/learning/progress',headers=a).json()['total'],1)
            self.assertEqual(c.get('/api/v1/learning/progress',headers=b).json()['total'],0)
            self.assertEqual(c.get('/api/v1/learning/recommend?level=bad',headers=a).status_code,422)
        with TestClient(app) as c:
            record = c.get('/api/v1/learning/progress', headers=a).json()['records'][0]
            self.assertEqual(record['card_id'], card)
            self.assertTrue(record['learned_at'])
            for field in ('title', 'module_theme', 'difficulty'):
                self.assertEqual(record[field], topic[field])

    def test_progress_keeps_records_for_removed_cards(self):
        learner = str(uuid4())
        with TestClient(app) as client:
            with SessionLocal() as db:
                db.add(LearningProgress(learner_id=learner, card_id='removed-card'))
                db.commit()
            progress = client.get('/api/v1/learning/progress', headers={'X-Learner-Id': learner}).json()
        self.assertEqual(progress['total'], 1)
        record = progress['records'][0]
        self.assertEqual(set(record), {'card_id', 'learned_at'})
        self.assertEqual(record['card_id'], 'removed-card')
        self.assertTrue(record['learned_at'])
