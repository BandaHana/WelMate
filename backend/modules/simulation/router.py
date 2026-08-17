"""模块3: 模拟案例判断 - API 路由"""

from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Dict

from .data import get_all_cases, get_case_by_id

router = APIRouter()


# ── 用户作答记录（内存版，重启会清零；后续可改数据库） ──
history_store: List[Dict] = []


class AnswerRequest(BaseModel):
    case_id: int
    choice: str  # "up" / "down" / "sideways"


class AnswerResponse(BaseModel):
    correct: bool
    score: int
    explanation: str
    total_attempts: int
    correct_rate: float


@router.get("/cases")
def list_cases(paid: bool = False):
    """获取案例列表。paid=True 可看全部（含付费案例）"""
    cases = get_all_cases()
    if not paid:
        cases = [c for c in cases if c["type"] != "premium"]
    return cases


@router.get("/cases/{case_id}")
def get_case(case_id: int):
    """获取单个案例详情"""
    case = get_case_by_id(case_id)
    if not case:
        return {"error": "案例不存在"}
    return case


@router.post("/answer", response_model=AnswerResponse)
def submit_answer(req: AnswerRequest):
    """用户作答 → 返回评分和解析"""
    case = get_case_by_id(req.case_id)
    if not case:
        return AnswerResponse(correct=False, score=0, explanation="案例不存在", total_attempts=0, correct_rate=0)

    correct = req.choice == case["answer"]
    score = 10 if correct else 0

    # 记录历史
    history_store.append({
        "case_id": req.case_id,
        "choice": req.choice,
        "correct": correct,
        "score": score,
    })

    total = len(history_store)
    correct_count = sum(1 for h in history_store if h["correct"])
    rate = round(correct_count / total * 100, 1) if total > 0 else 0

    return AnswerResponse(
        correct=correct,
        score=score,
        explanation=case["explanation"],
        total_attempts=total,
        correct_rate=rate,
    )


@router.get("/history")
def get_history():
    """查看近期评估记录"""
    recent = history_store[-10:]
    total = len(history_store)
    correct = sum(1 for h in history_store if h["correct"])
    return {
        "total_attempts": total,
        "correct_count": correct,
        "correct_rate": round(correct / total * 100, 1) if total > 0 else 0,
        "recent": recent,
    }
