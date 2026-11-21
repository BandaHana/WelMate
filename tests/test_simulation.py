import unittest
from uuid import uuid4
from tests.test_api import app, TestClient
from backend.modules.learning.topics import TOPICS
from backend.modules.simulation.data import CASES
from backend.modules.simulation.service import validate_cases


class SimulationTests(unittest.TestCase):
    def test_cases_cover_all_shared_topics_and_difficulties(self):
        validate_cases(CASES)
        self.assertEqual({case['theme'] for case in CASES}, set(TOPICS))
        self.assertEqual({case['difficulty'] for case in CASES}, {'L1', 'L1.5', 'L2', 'L2.5', 'L3'})
        coverage = {(case['theme'], case['difficulty']) for case in CASES}
        self.assertIn(('财务', 'L2.5'), coverage)
        self.assertIn(('保险', 'L1'), coverage)

    def test_public_cases_hide_all_answers(self):
        with TestClient(app) as c:
            cases=c.get('/api/v1/simulation/cases').json()
            self.assertGreaterEqual(sum(case['historical'] for case in cases),10)
            for case in cases:
                self.assertNotIn('answer',case);self.assertNotIn('explanation',case)
                detail=c.get(f"/api/v1/simulation/cases/{case['id']}").json()
                self.assertNotIn('answer',detail);self.assertNotIn('explanation',detail)
                for field in ('fact_answer','reason_answer','outcome','outcome_sources'):
                    self.assertNotIn(field,detail)
            self.assertEqual(c.get('/api/v1/simulation/cases/99').status_code,404)

    def test_grading_idempotency_isolation_and_persistence(self):
        a,b={'X-Learner-Id':str(uuid4())},{'X-Learner-Id':str(uuid4())}
        payload=dict(case_id=3,choice='B',fact_choice='A',reason_choice='A',attempt_id=str(uuid4()))
        with TestClient(app) as c:
            for _ in range(2):
                r=c.post('/api/v1/simulation/answer',json=payload,headers=a).json()
                self.assertEqual(r['score'],10);self.assertEqual(r['total_attempts'],1)
            self.assertEqual(c.post('/api/v1/simulation/answer',json=payload,headers=b).status_code,409)
            self.assertEqual(c.get('/api/v1/simulation/history',headers=b).json()['total_attempts'],0)
            self.assertEqual(c.post('/api/v1/simulation/answer',json={**payload,'choice':'D','attempt_id':str(uuid4())},headers=a).status_code,400)
        with TestClient(app) as c:
            self.assertEqual(c.get('/api/v1/simulation/history',headers=a).json()['total_attempts'],1)

    def test_partial_scores_recent_review_and_snapshot(self):
        from backend.database import SessionLocal
        from backend.models import SimulationCase
        a={'X-Learner-Id':str(uuid4())}
        with TestClient(app) as c:
            payload=dict(case_id=1,choice='A',fact_choice='B',reason_choice='C',attempt_id=str(uuid4()))
            feedback=c.post('/api/v1/simulation/answer',json=payload,headers=a).json()
            self.assertEqual(feedback['score'],4)
            self.assertEqual([p['score'] for p in feedback['scores']],[4,0,0])
            self.assertIn('以后一定盈利',feedback['answer_details'][1]['selected'])
            self.assertIn('必要开支',feedback['answer_details'][1]['reference'])
            history=c.get('/api/v1/simulation/history',headers=a).json()
            self.assertEqual(history['review_topics'][0]['theme'],'风险与配置')
            self.assertTrue(c.get('/api/v1/learning/related?theme=风险与配置').json()['cards'])
            with SessionLocal() as db:
                row=db.get(SimulationCase,1)
                row.content={**row.content,'explanation':'未来修订','fact_question':'未来新题干',
                             'fact_options':[dict(key='A',label='新的选项'),dict(key='B',label='另一选项'),dict(key='C',label='第三选项')]};db.commit()
            replay=c.post('/api/v1/simulation/answer',json=payload,headers=a).json()
            self.assertEqual(replay['explanation'],feedback['explanation'])
            stored=c.get(f"/api/v1/simulation/attempts/{payload['attempt_id']}",headers=a).json()
            self.assertEqual(stored['answer_details'],feedback['answer_details'])
            self.assertNotEqual(stored['answer_details'][1]['question'],'未来新题干')
            self.assertEqual(c.get(f"/api/v1/simulation/attempts/{payload['attempt_id']}",headers={'X-Learner-Id':str(uuid4())}).status_code,404)
            for _ in range(10):
                c.post('/api/v1/simulation/answer',json={**payload,'fact_choice':'A','reason_choice':'A','attempt_id':str(uuid4())},headers=a)
            self.assertEqual(c.get('/api/v1/simulation/history',headers=a).json()['review_topics'],[])
