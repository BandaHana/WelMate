"""Historical exercises: public prompts, rule-based grades and local history."""
from uuid import UUID
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from ...database import get_db
from ...identity import learner_id
from ...models import SimulationCase, SimulationAttempt, SimulationFeedback
from .service import public_case, grade, statistics

router = APIRouter()


class AnswerRequest(BaseModel):
    case_id: int
    choice: Literal['A','B','C','D']
    fact_choice: Literal['A','B','C','D']
    reason_choice: Literal['A','B','C','D']
    attempt_id: UUID


@router.get('/cases')
def list_cases(theme: str = '', difficulty: str = '', db: Session = Depends(get_db)):
    cases = [r.content for r in db.query(SimulationCase).order_by(SimulationCase.id).all()]
    return [public_case(c) for c in cases if (not theme or c['theme']==theme) and (not difficulty or c['difficulty']==difficulty)]


@router.get('/cases/{case_id}')
def get_case(case_id: int, db: Session = Depends(get_db)):
    row = db.get(SimulationCase, case_id)
    if row is None:
        raise HTTPException(404, '案例不存在')
    return public_case(row.content)


def replay(db, row, learner, req):
    detail = db.get(SimulationFeedback, row.id)
    submitted = dict(choice=req.choice, fact_choice=req.fact_choice, reason_choice=req.reason_choice)
    if row.learner_id != learner or row.case_id != req.case_id or detail is None or detail.content['submitted'] != submitted:
        raise HTTPException(409, '作答标识已使用，请开始新一轮练习')
    return {**detail.content, 'total_attempts': statistics(db,learner)['total_attempts']}


@router.post('/answer')
def submit_answer(req: AnswerRequest, learner: str = Depends(learner_id), db: Session = Depends(get_db)):
    existing = db.get(SimulationAttempt, str(req.attempt_id))
    if existing:
        return replay(db, existing, learner, req)
    case_row = db.get(SimulationCase, req.case_id)
    if case_row is None:
        raise HTTPException(404, '案例不存在')
    case = case_row.content
    for answer, field in [(req.choice,'options'),(req.fact_choice,'fact_options'),(req.reason_choice,'reason_options')]:
        if answer not in {o['key'] for o in case[field]}:
            raise HTTPException(400, '答案不属于本题选项')
    feedback = grade(case,req.choice,req.fact_choice,req.reason_choice)
    row = SimulationAttempt(id=str(req.attempt_id),learner_id=learner,case_id=req.case_id,
                            choice=req.choice,correct=feedback['correct'],score=feedback['score'])
    db.add(row)
    db.add(SimulationFeedback(attempt_id=row.id,content=feedback))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.get(SimulationAttempt, str(req.attempt_id))
        if existing is None:
            raise
        return replay(db,existing,learner,req)
    return {**feedback, 'total_attempts': statistics(db,learner)['total_attempts']}


@router.get('/history')
def history(learner: str = Depends(learner_id), db: Session = Depends(get_db)):
    return statistics(db,learner)


@router.get('/attempts/{attempt_id}')
def attempt(attempt_id: UUID, learner: str = Depends(learner_id), db: Session = Depends(get_db)):
    row = db.get(SimulationAttempt,str(attempt_id))
    if row is None or row.learner_id != learner:
        raise HTTPException(404,'记录不存在')
    detail = db.get(SimulationFeedback,row.id)
    return detail.content if detail else dict(score=row.score, explanation='旧版记录没有分项评分快照。')
