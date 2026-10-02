import unittest
from uuid import uuid4
from tests.test_api import app, TestClient


class SimulationTests(unittest.TestCase):
    def test_public_cases_hide_all_answers(self):
        with TestClient(app) as c:
            cases=c.get('/api/v1/simulation/cases').json()
            self.assertEqual(len(cases),3)
            for case in cases:
                self.assertNotIn('answer',case);self.assertNotIn('explanation',case)
                detail=c.get(f"/api/v1/simulation/cases/{case['id']}").json()
                self.assertNotIn('answer',detail);self.assertNotIn('explanation',detail)
            self.assertEqual(c.get('/api/v1/simulation/cases/99').status_code,404)

    def test_grading_idempotency_isolation_and_persistence(self):
        a,b={'X-Learner-Id':str(uuid4())},{'X-Learner-Id':str(uuid4())}
        payload=dict(case_id=3,choice='B',attempt_id=str(uuid4()))
        with TestClient(app) as c:
            for _ in range(2):
                r=c.post('/api/v1/simulation/answer',json=payload,headers=a).json()
                self.assertEqual(r['score'],10);self.assertEqual(r['total_attempts'],1)
            self.assertEqual(c.post('/api/v1/simulation/answer',json=payload,headers=b).status_code,409)
            self.assertEqual(c.get('/api/v1/simulation/history',headers=b).json()['total_attempts'],0)
            self.assertEqual(c.post('/api/v1/simulation/answer',json={**payload,'choice':'D','attempt_id':str(uuid4())},headers=a).status_code,400)
        with TestClient(app) as c:
            self.assertEqual(c.get('/api/v1/simulation/history',headers=a).json()['total_attempts'],1)
