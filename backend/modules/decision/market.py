"""User-initiated, dated daily market data; no fabricated price fallbacks."""
import math
import os
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import httpx
from sqlalchemy.exc import IntegrityError
from ...models import MarketCache

SOURCE = 'Tushare Pro 日线（未复权）'
SOURCE_URL = 'https://tushare.pro/document/2?doc_id=27'


class DataUnavailable(RuntimeError):
    def __init__(self, kind, message):
        self.kind = kind
        super().__init__(message)


def normalize_symbol(symbol):
    text=symbol.strip().upper()
    match=re.fullmatch(r'(?:(SH|SZ|BJ)[.]?)?(\d{6})(?:[.](SH|SZ|BJ))?',text)
    if not match:
        raise ValueError('请输入六位 A 股代码，可带 SH/SZ/BJ 市场后缀')
    prefix,code,suffix=match.groups()
    market='SH' if code.startswith(('60','68')) and not code.startswith('689') else 'SZ' if code.startswith(('00','30')) else 'BJ' if code.startswith(('43','83','87','92')) else None
    if market is None or (prefix and prefix!=market) or (suffix and suffix!=market):
        raise ValueError('当前仅支持沪深北普通 A 股代码，请检查市场后缀')
    return f'{code}.{market}'


def now_local():
    return datetime.now(ZoneInfo('Asia/Shanghai'))


def api_request(api_name, params, fields):
    token=os.getenv('TUSHARE_TOKEN','').strip()
    if not token:
        raise DataUnavailable('not_configured','尚未配置 TUSHARE_TOKEN；可使用本地关注列表和已有缓存。')
    try:
        r=httpx.post('https://api.tushare.pro',json=dict(api_name=api_name,token=token,params=params,fields=fields),timeout=8)
        if r.status_code==429:
            raise DataUnavailable('rate_limited','数据服务限流，请稍后再试。')
        r.raise_for_status(); value=r.json()
        if value.get('code')!=0:
            rate=any(word in str(value.get('msg','')).lower() for word in ('最多访问','频次','访问频率','too many','rate limit'))
            kind='rate_limited' if rate else 'permission_denied' if value.get('code')==2002 else 'provider_error'
            message='数据服务限流，请稍后再试。' if rate else '数据服务拒绝请求，请检查 Token 权限、额度和接口状态。'
            raise DataUnavailable(kind,message)
        data=value['data']
        return [dict(zip(data['fields'],row)) for row in data['items']]
    except DataUnavailable:
        raise
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        raise DataUnavailable('network_error','外部数据获取失败，请检查网络或稍后重试。') from None


def cache_put(db,key,content):
    row=db.get(MarketCache,key)
    if row is None:
        row=MarketCache(key=key);db.add(row)
    row.content=content;row.fetched_at=datetime.now(timezone.utc)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        row=db.get(MarketCache,key)
        row.content=content;row.fetched_at=datetime.now(timezone.utc);db.commit()


def cache_age(row):
    stamp=row.fetched_at.replace(tzinfo=timezone.utc) if row.fetched_at.tzinfo is None else row.fetched_at
    return (datetime.now(timezone.utc)-stamp).total_seconds()


def cached_api(db,api,params,fields,ttl=900):
    import json
    key=api+':'+json.dumps(params,sort_keys=True)
    cached=db.get(MarketCache,key)
    if cached and cache_age(cached)<ttl:
        return cached.content
    rows=api_request(api,params,fields)
    cache_put(db,key,rows)
    return rows


def search_stocks(db,keyword):
    keyword=keyword.strip()
    if not keyword:
        return []
    rows=cached_api(db,'stock_basic',{'list_status':'L'},'ts_code,name,market,list_status',86400)
    result=[]
    for r in rows:
        try:
            code=normalize_symbol(r['ts_code'])
        except (ValueError,KeyError):
            continue
        if keyword.lower() in code.lower() or keyword.lower() in r.get('name','').lower():
            result.append(dict(symbol=code,name=r['name']))
    return result[:20]


def number(value):
    try:
        n=float(value)
        return n if math.isfinite(n) else None
    except (ValueError,TypeError):
        return None


def fallback(db,symbol,error):
    cached=db.get(MarketCache,'quote:'+symbol)
    if cached and cache_age(cached)<=30*86400:
        return {**cached.content,'delivery':'stale_cache','error_kind':error.kind,'message':str(error),
                'price_analysis_allowed':False}
    return dict(symbol=symbol,name=symbol,status='unavailable',delivery='none',source=SOURCE,source_url=SOURCE_URL,
                error_kind=error.kind,message=str(error),as_of=None,price=None,price_analysis_allowed=False)


def get_quote(db,symbol,refresh=False):
    symbol=normalize_symbol(symbol)
    cached=db.get(MarketCache,'quote:'+symbol)
    # Even explicit refresh respects a one-minute cooling period.
    if cached and cache_age(cached)<(60 if refresh else 900):
        return {**cached.content,'delivery':'cache'}
    today=now_local().date()
    end=today.strftime('%Y%m%d'); start=(today-timedelta(days=35)).strftime('%Y%m%d')
    try:
        names=cached_api(db,'stock_basic',{'ts_code':symbol,'list_status':'L'},'ts_code,name,list_status',86400)
        if not names:
            raise DataUnavailable('unknown_symbol','数据源未找到正常上市的普通 A 股标的。')
        calendar=cached_api(db,'trade_cal',{'exchange':'SSE','start_date':start,'end_date':end},'cal_date,is_open,pretrade_date',86400)
        current=next((r for r in calendar if r.get('cal_date')==end),None)
        is_open=None if current is None else str(current.get('is_open'))=='1'
        warnings=[]
        try:
            susp=cached_api(db,'suspend_d',{'ts_code':symbol,'trade_date':end,'suspend_type':'S'},'trade_date,suspend_type,suspend_timing')
            suspended=bool(susp)
        except DataUnavailable:
            suspended=None;warnings.append('停复牌资料不可用，不能根据缺少行情推断停牌。')
        rows=cached_api(db,'daily',{'ts_code':symbol,'start_date':start,'end_date':end},'ts_code,trade_date,close,pre_close,pct_chg,vol,amount',60 if refresh else 900)
        rows=sorted([r for r in rows if r.get('ts_code')==symbol and start<=r.get('trade_date','')<=end],key=lambda r:r['trade_date'],reverse=True)
        latest=rows[0] if rows else {}
        price=number(latest.get('close'))
        if price is not None and price<=0:
            price=None
        as_of=latest.get('trade_date')
        if not price:
            raise DataUnavailable('missing_data','没有可核验的近期收盘价，不生成价格相关分析。')
        try:
            metrics=cached_api(db,'daily_basic',{'ts_code':symbol,'trade_date':as_of},'ts_code,trade_date,pe_ttm,pb,turnover_rate')
            m=next((r for r in metrics if r.get('ts_code')==symbol and r.get('trade_date')==as_of),{})
        except DataUnavailable:
            m={};warnings.append('估值指标未获取到；收盘行情仍可查看。')
        previous=number(rows[1].get('vol')) if len(rows)>1 else None
        volume=number(latest.get('vol'))
        volume_change=round((volume/previous-1)*100,2) if volume is not None and previous and previous>0 else None
        status='suspended' if suspended else 'closed_day' if is_open is False else 'daily_close'
        stamp=datetime.strptime(as_of,'%Y%m%d').date().isoformat()
        value=dict(symbol=symbol,name=names[0]['name'],source=SOURCE,source_url=SOURCE_URL,as_of=stamp,
                   fetched_at=datetime.now(timezone.utc).isoformat(),delivery='network',status=status,price=price,
                   change_pct=number(latest.get('pct_chg')),volume_lots=volume,volume_change_pct=volume_change,
                   amount_thousand_yuan=number(latest.get('amount')),pe_ttm=number(m.get('pe_ttm')),pb=number(m.get('pb')),
                   turnover_rate=number(m.get('turnover_rate')),suspension_verified=suspended,calendar_verified=is_open is not None,
                   warnings=warnings,price_analysis_allowed=False,
                   message='这是所标日期的日线收盘资料，不是当前实时行情。')
        cache_put(db,'quote:'+symbol,value)
        return value
    except DataUnavailable as error:
        return fallback(db,symbol,error)


def announcements(db,symbol):
    symbol=normalize_symbol(symbol)
    today=now_local().date()
    params={'ts_code':symbol,'start_date':(today-timedelta(days=30)).strftime('%Y%m%d'),'end_date':today.strftime('%Y%m%d')}
    try:
        rows=cached_api(db,'anns_d',params,'ts_code,ann_date,title,url',3600)
        items=[dict(title=r['title'],date=r['ann_date'],url=r['url'],kind='公司公告',source='Tushare 公告索引，内容以原始披露为准')
               for r in rows if r.get('ts_code')==symbol and r.get('title') and str(r.get('url','')).startswith(('http://','https://'))]
        items.sort(key=lambda x:x['date'],reverse=True)
        return {'items':items[:20],'source_url':'https://tushare.pro/document/2?doc_id=176'}
    except DataUnavailable as error:
        return {'items':[],'error_kind':error.kind,'message':str(error)}
