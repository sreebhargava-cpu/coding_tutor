from ..time_utils import utcnow
from datetime import datetime, timedelta
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Attempt, Weakness, TutorInteraction, MistakeNote, User
from ..auth import current_user, accessible_problem, visible_problems
from ..schemas import RecordAttemptRequest

router = APIRouter(prefix="/api/progress", tags=["Progress"])


def attempt_dict(a, db):
    from ..models import Problem

    p = db.get(Problem, a.problem_id)
    return {
        "id": a.id,
        "problem_id": a.problem_id,
        "problem_title": p.title if p else a.problem_id,
        "code": a.code,
        "reflection": a.reflection or "",
        "status": a.status,
        "bug_category": a.bug_category,
        "passed_tests": a.passed_tests,
        "total_tests": a.total_tests,
        "hints_used": a.hints_used,
        "is_solved": a.is_solved,
        "timestamp": a.created_at.isoformat() + "Z",
    }


@router.post("/attempt")
def record_attempt(
    payload: RecordAttemptRequest,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    problem = accessible_problem(db, user, payload.problem_id)
    solved = payload.status == "passed"
    if solved and (
        payload.total_tests != len(__import__("json").loads(problem.test_cases))
        or payload.passed_tests != payload.total_tests
        or not payload.total_tests
    ):
        raise HTTPException(422, "A solved attempt must pass every problem test")
    category = payload.bug_category or (payload.error_type or "logical_error")
    attempt = Attempt(
        **payload.model_dump(exclude={"bug_category"}),
        user_id=user.id,
        bug_category=category,
        is_solved=solved,
    )
    db.add(attempt)
    if not solved:
        weakness = (
            db.query(Weakness).filter_by(user_id=user.id, category=category).first()
        )
        if not weakness:
            weakness = Weakness(
                user_id=user.id,
                category=category,
                display_name=category.replace("_", " ").title(),
                mistake_count=0,
            )
            db.add(weakness)
        weakness.mistake_count += 1
        weakness.last_occurred = utcnow()
        note = (
            db.query(MistakeNote)
            .filter_by(user_id=user.id, problem_id=problem.id, category=category)
            .first()
        )
        if note:
            note.occurrences += 1
            note.due_at = utcnow()
        else:
            db.add(
                MistakeNote(
                    user_id=user.id,
                    problem_id=problem.id,
                    category=category,
                    note=payload.error_message
                    or f"Compare expected and actual output for {problem.title}.",
                )
            )
    else:
        for note in (
            db.query(MistakeNote)
            .filter_by(user_id=user.id, problem_id=problem.id)
            .all()
        ):
            note.review_count += 1
            note.due_at = utcnow() + timedelta(
                days=min(30, 2 ** min(note.review_count, 5))
            )
    db.commit()
    return {"status": "success", "attempt_id": attempt.id, "is_solved": solved}


@router.get("/summary")
def summary(db: Session = Depends(get_db), user: User = Depends(current_user)):
    problems = visible_problems(db, user).all()
    attempts = (
        db.query(Attempt)
        .filter_by(user_id=user.id)
        .order_by(Attempt.created_at.desc())
        .all()
    )
    solved = {a.problem_id for a in attempts if a.is_solved}
    weaknesses = (
        db.query(Weakness)
        .filter_by(user_id=user.id)
        .order_by(Weakness.mistake_count.desc())
        .all()
    )
    completion = round(100 * len(solved) / len(problems), 1) if problems else 0
    return {
        "problems_attempted": len({a.problem_id for a in attempts}),
        "problems_solved": len(solved),
        "total_problems": len(problems),
        "total_attempts": len(attempts),
        "completion_rate_percent": completion,
        "success_rate_percent": completion,
        "attempt_success_rate_percent": (
            round(100 * sum(a.is_solved for a in attempts) / len(attempts), 1)
            if attempts
            else 0
        ),
        "common_difficulties": [
            {
                "category": w.category,
                "display_name": w.display_name,
                "count": w.mistake_count,
            }
            for w in weaknesses
        ],
        "recurring_weaknesses": [w.display_name for w in weaknesses[:3]],
        "suggested_focus": "Open Learning path for practice based on your recent attempts and hint use.",
        "recent_attempts": [attempt_dict(a, db) for a in attempts[:10]],
    }


@router.get("/attempts")
def history(
    problem_id: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    query = db.query(Attempt).filter_by(user_id=user.id)
    if problem_id:
        query = query.filter_by(problem_id=problem_id)
    return [
        attempt_dict(a, db)
        for a in query.order_by(Attempt.created_at.desc(), Attempt.id.desc()).limit(200)
    ]


class Reflection(BaseModel):
    reflection: str = Field(max_length=4000)


@router.patch("/attempts/{attempt_id}")
def reflect(
    attempt_id: int,
    payload: Reflection,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    attempt = db.query(Attempt).filter_by(id=attempt_id, user_id=user.id).first()
    if not attempt:
        raise HTTPException(404, "Attempt not found")
    attempt.reflection = payload.reflection
    db.commit()
    return attempt_dict(attempt, db)


@router.post("/reset")
def reset(db: Session = Depends(get_db), user: User = Depends(current_user)):
    for model in (Attempt, Weakness, TutorInteraction, MistakeNote):
        db.query(model).filter_by(user_id=user.id).delete()
    db.commit()
    return {"status": "success", "message": "Your progress has been reset"}
