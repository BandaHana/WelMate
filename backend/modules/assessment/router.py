"""用户定级测试 API

无状态接口：前端驱动自适应流程，后端只负责"抽一道题"和"判一道题"。
- GET  /question?difficulty=L2&exclude=id1,id2  取题（不含正确答案）
- POST /grade {id, answer}                      判分，返回正确字母与解析
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Literal

from .questions import get_question, get_question_by_id

router = APIRouter()


class OptionOut(BaseModel):
    letter: str
    text: str


class QuestionOut(BaseModel):
    id: str
    stem: str
    options: list[OptionOut]
    difficulty: str


class GradeRequest(BaseModel):
    id: str
    answer: str


class GradeResponse(BaseModel):
    correct: bool
    correct_letter: str
    explanation: str


@router.get("/question", response_model=QuestionOut)
def fetch_question(difficulty: Literal["L1", "L1.5", "L2", "L2.5", "L3"] = "L2", exclude: str = ""):
    """按难度抽一道选择题。

    ``exclude`` 是逗号分隔的、本次测试已出过的题 id，用于避免重题；
    指定难度桶抽完时后端自动回退到相邻难度（±0.5 / ±1.0 ...）。
    """
    exclude_ids = {x.strip() for x in exclude.split(",") if x.strip()}
    q = get_question(difficulty=difficulty, exclude_ids=exclude_ids)
    if q is None:
        raise HTTPException(status_code=404, detail="题库已无可用题目")
    return QuestionOut(
        id=q["id"],
        stem=q["stem"],
        options=[OptionOut(**o) for o in q["options"]],
        difficulty=q["difficulty"],
    )


@router.post("/grade", response_model=GradeResponse)
def grade_answer(req: GradeRequest):
    """判一道题。答案为 A/B/C/D 单个字母（大小写不敏感）。"""
    q = get_question_by_id(req.id)
    if q is None:
        raise HTTPException(status_code=404, detail="题目不存在")
    given = (req.answer or "").strip().upper()
    if len(given) != 1 or given not in {o["letter"] for o in q["options"]}:
        raise HTTPException(status_code=400, detail="答案必须是该题的某个选项字母")
    return GradeResponse(
        correct=(given == q["correct_letter"]),
        correct_letter=q["correct_letter"],
        explanation=q["explanation"],
    )
