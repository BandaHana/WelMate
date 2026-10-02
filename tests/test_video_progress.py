import unittest
from uuid import uuid4
from tests.test_api import app, TestClient


class VideoTests(unittest.TestCase):
    def test_partial_updates_isolation_and_restart(self):
        a,b={'X-Learner-Id':str(uuid4())},{'X-Learner-Id':str(uuid4())}
        with TestClient(app) as c:
            video=c.get('/api/v1/learning/videos').json()['videos'][0]
            url=f"/api/v1/learning/videos/{video['bvid']}/progress"
            self.assertEqual(c.put(url,json={'favorite':True},headers=a).status_code,200)
            result=c.put(url,json={'completed':True,'later':True},headers=a).json()
            self.assertTrue(result['favorite']);self.assertTrue(result['completed'])
            self.assertEqual(c.get('/api/v1/learning/videos/progress',headers=b).json()['records'],[])
            self.assertEqual(c.put('/api/v1/learning/videos/unknown/progress',json={'favorite':True},headers=a).status_code,404)
            self.assertTrue(video['learning_topics']);self.assertIn('audit_status',video)
        with TestClient(app) as c:
            records=c.get('/api/v1/learning/videos/progress',headers=a).json()['records']
            self.assertEqual(len(records),1);self.assertTrue(records[0]['completed'])
            result=c.put(url,json={'favorite':False},headers=a).json()
            self.assertFalse(result['favorite']);self.assertTrue(result['completed'])
