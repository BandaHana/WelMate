"""Report evidence, user-supplied metrics and persistent simulated positions."""
from datetime import date
from uuid import uuid4
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy.orm import Session
from ...database import get_db
from ...identity import learner_id
from ...models import SimulatedPosition, WatchItem, StockView
from . import market
from .analysis import report_evidence, analyze_metrics, report_numbers

router=APIRouter()


class WatchRequest(BaseModel):
    name: str = Field(min_length=1,max_length=100)


def canonical(symbol):
    try:
        return market.normalize_symbol(symbol)
    except ValueError as error:
        raise HTTPException(422,str(error)) from None


@router.get('/stocks/search')
def search_stocks(keyword: str = '', db: Session = Depends(get_db)):
    try:
        return {'stocks':market.search_stocks(db,keyword),'source':'Tushare Pro 股票基础信息'}
    except market.DataUnavailable as error:
        return {'stocks':[],'error_kind':error.kind,'message':str(error)}


@router.get('/stocks/{symbol}')
def stock(symbol: str, refresh: bool = False, learner: str = Depends(learner_id), db: Session = Depends(get_db)):
    symbol=canonical(symbol)
    value=market.get_quote(db,symbol,refresh)
    db.add(StockView(id=str(uuid4()),learner_id=learner,symbol=symbol,source=value['source'],as_of=value['as_of']))
    db.commit()
    return value


@router.get('/stocks/{symbol}/announcements')
def announcements(symbol: str, db: Session = Depends(get_db)):
    return market.announcements(db,canonical(symbol))


@router.put('/watchlist/{symbol}')
def save_watch(symbol: str, req: WatchRequest, learner: str = Depends(learner_id), db: Session = Depends(get_db)):
    symbol=canonical(symbol)
    row=db.get(WatchItem,(learner,symbol))
    if row is None:
        row=WatchItem(learner_id=learner,symbol=symbol);db.add(row)
    row.name=req.name.strip()
    if not row.name:
        raise HTTPException(422,'名称不能为空')
    db.commit()
    return {'symbol':symbol,'name':row.name}


@router.get('/watchlist')
def watchlist(learner: str = Depends(learner_id), db: Session = Depends(get_db)):
    rows=db.query(WatchItem).filter_by(learner_id=learner).order_by(WatchItem.created_at.desc()).all()
    views=db.query(StockView).filter_by(learner_id=learner).order_by(StockView.viewed_at.desc()).limit(20).all()
    return {'items':[dict(symbol=r.symbol,name=r.name,created_at=r.created_at) for r in rows],
            'recent_views':[dict(symbol=r.symbol,source=r.source,as_of=r.as_of,viewed_at=r.viewed_at) for r in views]}


@router.delete('/watchlist/{symbol}')
def remove_watch(symbol: str, learner: str = Depends(learner_id), db: Session = Depends(get_db)):
    row=db.get(WatchItem,(learner,canonical(symbol)))
    if row is None:
        raise HTTPException(404,'关注标的不存在')
    db.delete(row);db.commit()
    return {'message':'已移除关注'}


class StockQuery(BaseModel):
    model_config=ConfigDict(allow_inf_nan=False, str_strip_whitespace=True)
    symbol: str = Field(min_length=1,max_length=24,pattern=r'^[A-Za-z0-9._-]+$')
    name: str = Field(min_length=1,max_length=100)
    source: str = Field(min_length=1,max_length=200)
    as_of: date
    price: float | None = Field(default=None,gt=0)
    change_pct: float | None = Field(default=None,ge=-100)
    pe: float | None = None
    industry_pe: float | None = None
    roe: float | None = None
    debt_ratio: float | None = Field(default=None,ge=0,le=100)
    shares: int | None = Field(default=None,gt=0,le=10000000)


class PositionRequest(StockQuery):
    price: float = Field(gt=0)
    shares: int = Field(gt=0,le=10000000)


class ReportRequest(BaseModel):
    symbol: str = Field(default='',max_length=24)
    content: str = Field(min_length=20,max_length=50000)
    source: str = Field(default='用户提供研报文本',min_length=1,max_length=200)


@router.post('/analyze')
def analyze_stock(req: StockQuery):
    return analyze_metrics(req)


@router.post('/analyze-report')
def analyze_report(req: ReportRequest):
    sentences,risks,positive=report_evidence(req.content)
    if not sentences:
        raise HTTPException(400,'文本中没有可解析内容')
    selected=[s for s in sentences if any(w in s['text'] for w in ('营收','收入','利润','现金流','风险','业务'))][:4] or sentences[:3]
    evidence={s['id']:s for s in [*selected,*risks,*positive]}
    return dict(symbol=req.symbol,source=req.source,summary='\n'.join(f"[{s['id']}] {s['text']}" for s in selected),
                risk_points=[f"[{s['id']}] {s['text']}" for s in risks],positive_points=[f"[{s['id']}] {s['text']}" for s in positive],
                evidence=list(evidence.values()),method='原文句子提取与关键词归类',
                numbers=report_numbers(req.content),
                suggestion='核对报告期、数据口径和原始披露；这里展示原文线索，不据此给出买卖结论。',
                limitations=['仅解析提供的文本，不验证报告真实性。','关键词归类可能遗漏信息；无匹配不代表不存在风险。'])


@router.put('/portfolio/{symbol}',deprecated=True)
def save_position(symbol: str,req: PositionRequest,learner: str=Depends(learner_id),db: Session=Depends(get_db)):
    if symbol != req.symbol:
        raise HTTPException(400,'标的代码与路径不一致')
    row=db.get(SimulatedPosition,(learner,symbol))
    if row is None:
        row=SimulatedPosition(learner_id=learner,symbol=symbol);db.add(row)
    for field in ('name','shares','source'):
        setattr(row,field,getattr(req,field))
    row.entry_price=req.price;row.as_of=req.as_of.isoformat()
    db.commit()
    return {'message':'模拟持仓已保存','symbol':symbol}


@router.get('/portfolio',deprecated=True)
def portfolio(learner: str=Depends(learner_id),db: Session=Depends(get_db)):
    rows=db.query(SimulatedPosition).filter_by(learner_id=learner).all()
    return {'positions':[dict(symbol=r.symbol,name=r.name,shares=r.shares,entry_price=r.entry_price,
                             source=r.source,as_of=r.as_of,nominal_value=round(r.shares*r.entry_price,2)) for r in rows]}


@router.delete('/portfolio/{symbol}',deprecated=True)
def remove_position(symbol: str,learner: str=Depends(learner_id),db: Session=Depends(get_db)):
    row=db.get(SimulatedPosition,(learner,symbol))
    if row is None:
        raise HTTPException(404,'模拟持仓不存在')
    db.delete(row);db.commit()
    return {'message':'模拟持仓已移除'}
