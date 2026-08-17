"""模块4: 理财决策辅助 - API 路由"""

from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional, List

router = APIRouter()


# ── 模拟持仓追踪（内存） ──
portfolio: dict = {}


class StockQuery(BaseModel):
    symbol: str
    name: str


class StockAnalysis(BaseModel):
    symbol: str
    name: str
    verdict: str
    reason: str
    skills_used: List[str]
    price: float
    change_pct: float


class ReportRequest(BaseModel):
    symbol: str
    content: str


class ReportAnalysis(BaseModel):
    summary: str
    risk_points: List[str]
    positive_points: List[str]
    suggestion: str


@router.post("/analyze", response_model=StockAnalysis)
def analyze_stock(req: StockQuery):
    """分析个股买卖时机（模拟数据，后续接入爬虫+LLM）"""
    # 模拟目前市场行情判断
    return StockAnalysis(
        symbol=req.symbol,
        name=req.name,
        verdict="🟢 建议买入",
        reason="当前 PE 处于历史低位（15.2），低于行业平均（25.6），且近期有业绩支撑。",
        skills_used=[
            "📌 ROE选股法（@财经林妹妹）— 连续5年ROE>15%",
            "📌 估值百分位法（@银行螺丝钉）— 当前PE处于近5年30%分位",
        ],
        price=42.50,
        change_pct=+1.2,
    )


@router.post("/buy")
def buy_stock(req: StockQuery):
    """模拟买入，加入追踪列表"""
    portfolio[req.symbol] = {"name": req.name, "shares": 100}
    return {"message": f"已买入 {req.name}（{req.symbol}），加入追踪列表"}


@router.get("/portfolio")
def get_portfolio():
    """查看持仓追踪"""
    if not portfolio:
        return {"message": "暂无持仓"}
    return portfolio


@router.post("/analyze-report", response_model=ReportAnalysis)
def analyze_report(req: ReportRequest):
    """分析用户上传的研报"""
    return ReportAnalysis(
        summary=f"对 {req.symbol} 的研报分析完成，核心结论偏积极。",
        risk_points=[
            "行业竞争加剧，市场份额略有下降",
            "原材料成本上升可能影响毛利率",
        ],
        positive_points=[
            "营收同比增长 15%，超预期",
            "新业务线增速达 40%，增长潜力大",
        ],
        suggestion="✅ 建议持有，关注下季度毛利率数据，若持续改善可加仓。",
    )
