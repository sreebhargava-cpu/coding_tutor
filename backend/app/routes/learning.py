from ..time_utils import utcnow
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from ..auth import current_user, visible_problems
from ..database import get_db
from ..models import Attempt, MistakeNote, User, Problem

router = APIRouter(prefix="/api/learning", tags=["Learning"])


def learning_path(db, user):
    problems = visible_problems(db, user).order_by(Problem.order_index).all()
    attempts = (
        db.query(Attempt)
        .filter_by(user_id=user.id)
        .order_by(Attempt.created_at.desc(), Attempt.id.desc())
        .all()
    )
    by_id = {p.id: p for p in problems}
    groups = {}
    for p in problems:
        groups.setdefault(p.category, [])
    for a in attempts:
        if a.problem_id in by_id:
            groups[by_id[a.problem_id].category].append(a)
    mastery = []
    for category, records in groups.items():
        # Recent evidence has more weight. Hinted successes provide less independent evidence.
        recent = records[:10]
        weights = [0.85**i for i in range(len(recent))]
        score = (
            round(
                100
                * sum(
                    w * (max(0.4, 1 - a.hints_used * 0.15) if a.is_solved else 0)
                    for a, w in zip(recent, weights)
                )
                / sum(weights)
            )
            if weights
            else 0
        )
        mastery.append(
            {
                "category": category,
                "score": score,
                "attempts": len(records),
                "level": (
                    "Mastered"
                    if score >= 80
                    and len({a.problem_id for a in recent if a.is_solved}) >= 2
                    else "Practicing" if records else "New"
                ),
            }
        )
    scores = {m["category"]: m["score"] for m in mastery}
    solved = {a.problem_id for a in attempts if a.is_solved}
    due = (
        db.query(MistakeNote)
        .filter(MistakeNote.user_id == user.id, MistakeNote.due_at <= utcnow())
        .all()
    )
    due_ids = {n.problem_id for n in due}
    difficulty = {"Beginner": 0, "Intermediate": 1, "Advanced": 2}
    candidates = sorted(
        problems,
        key=lambda p: (
            p.id not in due_ids,
            p.id in solved,
            scores[p.category] >= 80,
            difficulty.get(p.difficulty, 1),
            scores[p.category],
            p.order_index,
        ),
    )
    recommendations = []
    for p in candidates[:6]:
        reason = (
            "Revision due: revisit a previous mistake"
            if p.id in due_ids
            else (
                f"Build {p.category} mastery ({scores[p.category]}%)"
                if p.id not in solved
                else "Revisit without hints to strengthen independent recall"
            )
        )
        recommendations.append(
            {
                "id": p.id,
                "title": p.title,
                "category": p.category,
                "difficulty": p.difficulty,
                "reason": reason,
            }
        )
    return {
        "mastery": mastery,
        "recommendations": recommendations,
        "reviews_due": len(due),
    }


@router.get("/path")
def path(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return learning_path(db, user)


@router.get("/notebook")
def notebook(db: Session = Depends(get_db), user: User = Depends(current_user)):
    problems = {p.id: p for p in visible_problems(db, user)}
    result = []
    for n in (
        db.query(MistakeNote).filter_by(user_id=user.id).order_by(MistakeNote.due_at)
    ):
        p = problems.get(n.problem_id)
        if not p:
            continue
        similar = next(
            (q for q in problems.values() if q.category == p.category and q.id != p.id),
            p,
        )
        result.append(
            {
                "id": n.id,
                "problem_id": n.problem_id,
                "title": p.title,
                "category": n.category,
                "note": n.note,
                "occurrences": n.occurrences,
                "review_count": n.review_count,
                "due_at": n.due_at.isoformat() + "Z",
                "due": n.due_at <= utcnow(),
                "practice_id": similar.id,
                "practice_title": similar.title,
            }
        )
    return result


class NoteEdit(BaseModel):
    note: str = Field(max_length=4000)


@router.patch("/notebook/{note_id}")
def edit_note(
    note_id: int,
    payload: NoteEdit,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    note = db.query(MistakeNote).filter_by(id=note_id, user_id=user.id).first()
    if not note:
        raise HTTPException(404, "Note not found")
    note.note = payload.note
    db.commit()
    return {"status": "saved"}


# Answers stay on the server until the learner has made a prediction.
PREDICTIONS = [
    {
        "id": "loop",
        "concept": "Loops",
        "code": "total = 0\nfor n in range(1, 4):\n    total += n\nprint(total)",
        "answer": "6",
        "explanation": "range(1, 4) produces 1, 2, 3; their sum is 6.",
    },
    {
        "id": "alias",
        "concept": "Lists",
        "code": "a = [1, 2]\nb = a\nb.append(3)\nprint(len(a))",
        "answer": "3",
        "explanation": "Both names reference the same list; appending through b also changes a.",
    },
    {
        "id": "slice",
        "concept": "Strings",
        "code": "word = 'python'\nprint(word[1:4])",
        "answer": "yth",
        "explanation": "The start index is included and the stop index is excluded.",
    },
    {
        "id": "return",
        "concept": "Functions",
        "code": "def double(n):\n    return n * 2\nprint(double(3) + 1)",
        "answer": "7",
        "explanation": "double(3) returns 6, then the caller adds 1.",
    },
    {
        "id": "condition",
        "concept": "Conditions",
        "code": "x = 5\nif x > 3 and x < 10:\n    print('inside')\nelse:\n    print('outside')",
        "answer": "inside",
        "explanation": "Both comparisons are true, so the first branch runs.",
    },
]


@router.get("/predictions")
def predictions(user: User = Depends(current_user)):
    return [{k: q[k] for k in ("id", "concept", "code")} for q in PREDICTIONS]


class Prediction(BaseModel):
    answer: str = Field(max_length=1000)


@router.post("/predictions/{quiz_id}")
def check_prediction(
    quiz_id: str, payload: Prediction, user: User = Depends(current_user)
):
    quiz = next((q for q in PREDICTIONS if q["id"] == quiz_id), None)
    if not quiz:
        raise HTTPException(404, "Exercise not found")
    return {
        "correct": payload.answer.strip() == quiz["answer"],
        "answer": quiz["answer"],
        "explanation": quiz["explanation"],
    }
