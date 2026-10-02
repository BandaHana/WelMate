"""Report evidence, user-supplied metrics and persistent simulated positions."""
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy.orm import Session
from ...database import get_db
from ...identity import learner_id
from ...models import SimulatedPosition
from .analysis import report_evidence, analyze_metrics

router=APIRouter()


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
    model_config=ConfigDict(str_strip_whitespace=True)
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
                suggestion='核对报告期、数据口径和原始披露；这里展示原文线索，不据此给出买卖结论。',
                limitations=['仅解析提供的文本，不验证报告真实性。','关键词归类可能遗漏信息；无匹配不代表不存在风险。'])


@router.put('/portfolio/{symbol}')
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


@router.get('/portfolio')
def portfolio(learner: str=Depends(learner_id),db: Session=Depends(get_db)):
    rows=db.query(SimulatedPosition).filter_by(learner_id=learner).all()
    return {'positions':[dict(symbol=r.symbol,name=r.name,shares=r.shares,entry_price=r.entry_price,
                             source=r.source,as_of=r.as_of,nominal_value=round(r.shares*r.entry_price,2)) for r in rows]}


@router.delete('/portfolio/{symbol}')
def remove_position(symbol: str,learner: str=Depends(learner_id),db: Session=Depends(get_db)):
    row=db.get(SimulatedPosition,(learner,symbol))
    if row is None:
        raise HTTPException(404,'模拟持仓不存在')
    db.delete(row);db.commit()
    return {'message':'模拟持仓已移除'}
