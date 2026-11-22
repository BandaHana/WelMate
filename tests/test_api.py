import os
import tempfile
import unittest

_temp = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{_temp.name}/test.db"

from fastapi.testclient import TestClient
from backend.app import app
from backend.modules.assessment.questions import load_questions


class APITests(unittest.TestCase):
    def test_startup_seeds_and_assessment_hides_answer(self):
        with TestClient(app) as client:
            health = client.get('/health').json()
            self.assertEqual(health['knowledge_counts']['knowledge_card'], 334)
            self.assertEqual(client.get('/api/v1/assessment/question?difficulty=L0').status_code,422)
            q = client.get('/api/v1/assessment/question').json()
            self.assertNotIn('correct_letter', q)
            full = next(x for x in load_questions() if x['id'] == q['id'])
            result = client.post('/api/v1/assessment/grade', json={'id': q['id'], 'answer': full['correct_letter'].lower()})
            self.assertTrue(result.json()['correct'])
            self.assertEqual(client.post('/api/v1/assessment/grade', json={'id': q['id'], 'answer': 'X'}).status_code, 400)
