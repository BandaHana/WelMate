import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from uuid import uuid4
from tests.test_api import app, TestClient
from backend.database import SessionLocal
from backend.models import MarketCache
from backend.modules.decision import market


class MarketTests(unittest.TestCase):
    def setUp(self):
        with TestClient(app):
            with SessionLocal() as db:
                db.query(MarketCache).delete();db.commit()
        self.headers={'X-Learner-Id':str(uuid4())}

    def provider(self,api,params,fields):
        symbol=params.get('ts_code','600519.SH')
        data={
            'stock_basic':[dict(ts_code=symbol,name='测试股票',list_status='L')],
            'trade_cal':[dict(cal_date='20261002',is_open=0)],
            'suspend_d':[],
            'daily':[dict(ts_code=symbol,trade_date='20260930',close=10,pre_close=8,pct_chg=25,vol=100,amount=1000),
                     dict(ts_code=symbol,trade_date='20260929',close=8,vol=50)],
            'daily_basic':[dict(ts_code=symbol,trade_date='20260930',pe_ttm=12,pb=2)],
            'anns_d':[dict(ts_code=symbol,ann_date='20260930',title='测试公告',url='https://example.com/report.pdf')],
        }
        return data[api]

    def test_dated_daily_closed_day_cache_and_user_views(self):
        with TestClient(app) as c, patch.object(market,'api_request',side_effect=self.provider) as transport, patch.object(market,'now_local',return_value=datetime(2026,10,2,tzinfo=timezone.utc)):
            value=c.get('/api/v1/decision/stocks/600519',headers=self.headers).json()
            self.assertEqual((value['status'],value['as_of'],value['volume_change_pct']),('closed_day','2026-09-30',100))
            self.assertFalse(value['price_analysis_allowed'])
            n=transport.call_count
            self.assertEqual(c.get('/api/v1/decision/stocks/600519?refresh=true',headers=self.headers).json()['delivery'],'cache')
            self.assertEqual(transport.call_count,n)
            self.assertEqual(len(c.get('/api/v1/decision/watchlist',headers=self.headers).json()['recent_views']),2)
            news=c.get('/api/v1/decision/stocks/600519/announcements').json()['items']
            self.assertEqual(news[0]['date'],'20260930')
            self.assertEqual(c.get('/api/v1/decision/stocks/DEMO',headers=self.headers).status_code,422)

    def test_suspension_partial_metrics_missing_data_and_stale_fallback(self):
        def partial(api,params,fields):
            if api=='suspend_d':return [dict(trade_date='20261002',suspend_type='S')]
            if api=='daily_basic':raise market.DataUnavailable('permission_denied','没有权限')
            return self.provider(api,params,fields)
        with TestClient(app) as c, patch.object(market,'api_request',side_effect=partial), patch.object(market,'now_local',return_value=datetime(2026,10,2,tzinfo=timezone.utc)):
            value=c.get('/api/v1/decision/stocks/600519',headers=self.headers).json()
            self.assertEqual(value['status'],'suspended');self.assertIsNone(value['pe_ttm'])
            with SessionLocal() as db:
                db.query(MarketCache).update({'fetched_at':datetime.now(timezone.utc)-timedelta(hours=2)});db.commit()
            with patch.object(market,'api_request',side_effect=market.DataUnavailable('network_error','断网')):
                value=c.get('/api/v1/decision/stocks/600519',headers=self.headers).json()
                self.assertEqual(value['delivery'],'stale_cache');self.assertFalse(value['price_analysis_allowed'])
                missing=c.get('/api/v1/decision/stocks/000001',headers=self.headers).json()
                self.assertIsNone(missing['price']);self.assertEqual(missing['status'],'unavailable')
            with SessionLocal() as db:
                db.query(MarketCache).delete();db.commit()
            with patch.object(market,'api_request',side_effect=lambda api,p,f: [] if api=='daily' else self.provider(api,p,f)):
                self.assertEqual(c.get('/api/v1/decision/stocks/600519',headers=self.headers).json()['error_kind'],'missing_data')

    def test_watchlist_offline_isolation_update_and_restart(self):
        other={'X-Learner-Id':str(uuid4())}
        with TestClient(app) as c:
            for name in ('测试','新名称'):
                self.assertEqual(c.put('/api/v1/decision/watchlist/600519',headers=self.headers,json={'name':name}).status_code,200)
            self.assertEqual(c.get('/api/v1/decision/watchlist',headers=other).json()['items'],[])
        with TestClient(app) as c:
            items=c.get('/api/v1/decision/watchlist',headers=self.headers).json()['items']
            self.assertEqual(len(items),1);self.assertEqual(items[0]['name'],'新名称')
            self.assertEqual(c.delete('/api/v1/decision/watchlist/600519',headers=other).status_code,404)
            self.assertEqual(c.delete('/api/v1/decision/watchlist/600519',headers=self.headers).status_code,200)

    def test_missing_token_and_provider_errors_are_sanitized(self):
        with patch.dict('os.environ',{'TUSHARE_TOKEN':''}), patch('httpx.post') as post:
            with self.assertRaises(market.DataUnavailable) as e:market.api_request('daily',{},'close')
            self.assertEqual(e.exception.kind,'not_configured');post.assert_not_called()
        import httpx
        with patch.dict('os.environ',{'TUSHARE_TOKEN':'secret'}), patch('httpx.post',return_value=httpx.Response(200,json={'code':2002,'msg':'secret details'},request=httpx.Request('POST','https://api.tushare.pro'))):
            with self.assertRaises(market.DataUnavailable) as e:market.api_request('daily',{},'close')
            self.assertNotIn('secret',str(e.exception))
        for status,body in [(429,{}),(200,{'code':-2001,'msg':'每分钟最多访问 100 次 secret'})]:
            with patch.dict('os.environ',{'TUSHARE_TOKEN':'secret'}), patch('httpx.post',return_value=httpx.Response(status,json=body,request=httpx.Request('POST','https://api.tushare.pro'))):
                with self.assertRaises(market.DataUnavailable) as e:market.api_request('daily',{},'close')
                self.assertEqual(e.exception.kind,'rate_limited')
                self.assertNotIn('secret',str(e.exception))
