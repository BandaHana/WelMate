"""Case seeding, immutable feedback and recent-topic review."""
from collections import defaultdict
from datetime import date
from ...models import SimulationCase, SimulationAttempt, SimulationFeedback
from .data import CASES

PUBLIC_FIELDS = ('id', 'title', 'year', 'background', 'question', 'options', 'theme', 'difficulty',
                 'historical', 'decision_at', 'known_information', 'fact_question', 'fact_options',
                 'reason_question', 'reason_options', 'sources', 'rubric', 'checked_at', 'review_status')


def validate_cases(cases):
    if len({c['id'] for c in cases}) != len(cases):
        raise ValueError('重复案例编号')
    for case in cases:
        for field, options in [('answer', 'options'), ('fact_answer', 'fact_options'), ('reason_answer', 'reason_options')]:
            if case[field] not in {o['key'] for o in case[options]}:
                raise ValueError('无效评分选项')
        if case['historical']:
            cutoff = date.fromisoformat(case['decision_at'])
            if any(date.fromisoformat(s['published']) > cutoff for s in case['sources']):
                raise ValueError('题面资料晚于判断日期')
            if any(date.fromisoformat(s['published']) <= cutoff for s in case['outcome_sources']):
                raise ValueError('后续资料日期应晚于判断日期')


def ensure_cases(db):
    validate_cases(CASES)
    for case in CASES:
        row = db.get(SimulationCase, case['id'])
        if row is None:
            db.add(SimulationCase(id=case['id'], content=case))
        elif row.content != case:
            row.content = case
    db.commit()


def public_case(case):
    return {k: case[k] for k in PUBLIC_FIELDS}


def grade(case, choice, fact_choice, reason_choice):
    parts = [dict(dimension='判断', score=4 if choice == case['answer'] else 0, max_score=4),
             dict(dimension='事实识别', score=3 if fact_choice == case['fact_answer'] else 0, max_score=3),
             dict(dimension='判断依据与风险意识', score=3 if reason_choice == case['reason_answer'] else 0, max_score=3)]
    total = sum(p['score'] for p in parts)
    answers=[]
    for dimension,question,options,selected,reference in [
        ('判断',case['question'],case['options'],choice,case['answer']),
        ('事实识别',case['fact_question'],case['fact_options'],fact_choice,case['fact_answer']),
        ('判断依据与风险意识',case['reason_question'],case['reason_options'],reason_choice,case['reason_answer']),
    ]:
        labels={o['key']:o['label'] for o in options}
        answers.append(dict(dimension=dimension,question=question,
                            selected=f'{selected}. {labels[selected]}',reference=f'{reference}. {labels[reference]}'))
    return dict(correct=total == 10, score=total, scores=parts, correct_letter=case['answer'],
                fact_answer=case['fact_answer'], reason_answer=case['reason_answer'], explanation=case['explanation'],
                outcome=case['outcome'], outcome_sources=case['outcome_sources'], alternative=case['alternative'],
                theme=case['theme'], title=case['title'], answer_details=answers,
                decision_at=case['decision_at'],known_information=case['known_information'],sources=case['sources'],
                submitted=dict(choice=choice, fact_choice=fact_choice, reason_choice=reason_choice))


def statistics(db, learner):
    rows = db.query(SimulationAttempt).filter_by(learner_id=learner).order_by(SimulationAttempt.created_at.desc(), SimulationAttempt.id.desc()).all()
    recent = []
    deficits = defaultdict(list)
    for row in rows[:10]:
        detail = db.get(SimulationFeedback, row.id)
        feedback = detail.content if detail else {}
        recent.append(dict(attempt_id=row.id, case_id=row.case_id, title=feedback.get('title', f'案例 {row.case_id}'),
                           choice=row.choice, correct=row.correct, score=row.score, created_at=row.created_at,
                           theme=feedback.get('theme'), scores=feedback.get('scores', [])))
        if feedback.get('theme') and row.score < 10:
            deficits[feedback['theme']].append(10-row.score)
    review = [dict(theme=theme, missed_attempts=len(scores), lost_points=sum(scores),
                   reason=f'最近十次中有 {len(scores)} 次未满分，合计缺失 {sum(scores)} 分') for theme,scores in deficits.items()]
    review.sort(key=lambda r: (-r['lost_points'], -r['missed_attempts'], r['theme']))
    correct = sum(r.correct for r in rows)
    return dict(total_attempts=len(rows), correct_count=correct,
                correct_rate=round(correct/len(rows)*100,1) if rows else 0, recent=recent, review_topics=review)
