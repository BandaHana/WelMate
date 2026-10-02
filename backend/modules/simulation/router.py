"""Historical risk exercises with answers disclosed only after submission."""
from uuid import uuid4, UUID
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from ...database import get_db
from ...identity import learner_id
from ...models import SimulationAttempt
from .data import get_all_cases, get_case_by_id

router = APIRouter()


class AnswerRequest(BaseModel):
    case_id: int
    choice: Literal['A','B','C','D']
    attempt_id: UUID


def public_case(case):
    return {k:v for k,v in case.items() if k not in ('answer','explanation')}


def statistics(db, learner):
    rows = db.query(SimulationAttempt).filter_by(learner_id=learner).order_by(SimulationAttempt.created_at.desc()).all()
    correct = sum(r.correct for r in rows)
    return dict(total_attempts=len(rows), correct_count=correct,
                correct_rate=round(correct / len(rows)*100,1) if rows else 0,
                recent=[dict(case_id=r.case_id,choice=r.choice,correct=r.correct,score=r.score,created_at=r.created_at) for r in rows[:10]])


@router.get('/cases')
def list_cases():
    return [public_case(c) for c in get_all_cases()]


@router.get('/cases/{case_id}')
def get_case(case_id: int):
    case = get_case_by_id(case_id)
    if not case:
        raise HTTPException(404,'案例不存在')
    return public_case(case)


@router.post('/answer')
def submit_answer(req: AnswerRequest, learner: str = Depends(learner_id), db: Session = Depends(get_db)):
    case = get_case_by_id(req.case_id)
    if not case:
        raise HTTPException(404,'案例不存在')
    if req.choice not in {o['key'] for o in case['options']}:
        raise HTTPException(400,'答案不属于本题选项')
    existing = db.get(SimulationAttempt,str(req.attempt_id))
    if existing:
        if existing.learner_id != learner or existing.case_id != req.case_id or existing.choice != req.choice:
            raise HTTPException(409,'作答标识已使用，请开始新一轮练习')
        row = existing
    else:
        correct = req.choice == case['answer']
        row = SimulationAttempt(id=str(req.attempt_id),learner_id=learner,case_id=req.case_id,
                                choice=req.choice,correct=correct,score=10 if correct else 0)
        db.add(row)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            row = db.get(SimulationAttempt, str(req.attempt_id))
            if row is None:
                raise
            if row.learner_id != learner or row.case_id != req.case_id or row.choice != req.choice:
                raise HTTPException(409, '作答标识已使用，请开始新一轮练习')
    stats = statistics(db,learner)
    return dict(correct=row.correct,score=row.score,correct_letter=case['answer'],explanation=case['explanation'],
                total_attempts=stats['total_attempts'],correct_rate=stats['correct_rate'])


@router.get('/history')
def history(learner: str = Depends(learner_id), db: Session = Depends(get_db)):
    return statistics(db,learner)
