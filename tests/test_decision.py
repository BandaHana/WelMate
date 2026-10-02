import unittest
from uuid import uuid4
from tests.test_api import app, TestClient


class DecisionTests(unittest.TestCase):
    def test_reports_depend_on_input_and_have_exact_evidence(self):
        texts=['  公司营业收入增长15%。毛利率下降，存在竞争风险。经营现金流改善。  ',
               '公司发生亏损，收入下降20%。经营现金流减少，存在债务违约风险。']
        with TestClient(app) as c:
            results=[c.post('/api/v1/decision/analyze-report',json={'content':t}).json() for t in texts]
            self.assertNotEqual(results[0]['summary'],results[1]['summary'])
            self.assertTrue(results[0]['positive_points']);self.assertFalse(results[1]['positive_points'])
            for text,r in zip(texts,results):
                for e in r['evidence']:
                    self.assertEqual(text[e['start']:e['end']],e['text'])
            self.assertEqual(c.post('/api/v1/decision/analyze-report',json={'content':'短文本'}).status_code,422)

    def test_metric_comparisons_missing_fields_and_finite_values(self):
        payload=dict(symbol='ABC',name='示例',source='测试录入',as_of='2026-10-02',pe=10,industry_pe=20,price=5,shares=100)
        with TestClient(app) as c:
            r=c.post('/api/v1/decision/analyze',json=payload).json()
            self.assertIn('-50.00%',r['comparisons'][0]);self.assertIn('500.00',r['comparisons'][1])
            self.assertIn('净资产收益率',r['missing_fields']);self.assertNotIn('建议买入',str(r))
            self.assertEqual(c.post('/api/v1/decision/analyze',json={**payload,'price':-1}).status_code,422)
            self.assertEqual(c.post('/api/v1/decision/analyze',json={**payload,'price':'NaN'}).status_code,422)
            r=c.post('/api/v1/decision/analyze',json={**payload,'pe':-5}).json()
            self.assertIn('不适用',r['comparisons'][0])

    def test_portfolio_isolation_update_restart_and_removal(self):
        a,b={'X-Learner-Id':str(uuid4())},{'X-Learner-Id':str(uuid4())}
        payload=dict(symbol='ABC',name='示例',source='教学输入',as_of='2026-10-02',price=5,shares=100)
        with TestClient(app) as c:
            for _ in range(2):self.assertEqual(c.put('/api/v1/decision/portfolio/ABC',json=payload,headers=a).status_code,200)
            positions=c.get('/api/v1/decision/portfolio',headers=a).json()['positions']
            self.assertEqual(len(positions),1);self.assertEqual(positions[0]['nominal_value'],500)
            self.assertEqual(c.get('/api/v1/decision/portfolio',headers=b).json()['positions'],[])
            self.assertEqual(c.delete('/api/v1/decision/portfolio/ABC',headers=b).status_code,404)
        with TestClient(app) as c:
            self.assertEqual(len(c.get('/api/v1/decision/portfolio',headers=a).json()['positions']),1)
            self.assertEqual(c.delete('/api/v1/decision/portfolio/ABC',headers=a).status_code,200)
            self.assertEqual(c.get('/api/v1/decision/portfolio',headers=a).json()['positions'],[])
