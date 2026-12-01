import secrets
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from ..auth import current_user, require_teacher, accessible_problem
from ..database import get_db
from ..models import Classroom, Membership, Assignment, Attempt, Weakness, User

router = APIRouter(prefix="/api/classes", tags=["Classrooms"])


class ClassCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class Join(BaseModel):
    code: str = Field(min_length=1, max_length=32)


class Assign(BaseModel):
    problem_id: str
    title: str = Field(min_length=1, max_length=120)
    due_at: datetime | None = None


def owned(db, user, class_id):
    c = db.query(Classroom).filter_by(id=class_id, teacher_id=user.id).first()
    if not c:
        raise HTTPException(404, "Classroom not found")
    return c


@router.get("")
def list_classes(db: Session = Depends(get_db), user: User = Depends(current_user)):
    if user.role == "teacher":
        classes = db.query(Classroom).filter_by(teacher_id=user.id).all()
    else:
        classes = (
            db.query(Classroom)
            .join(Membership)
            .filter(Membership.user_id == user.id)
            .all()
        )
    result = []
    for c in classes:
        assignments = db.query(Assignment).filter_by(classroom_id=c.id).all()
        result.append(
            {
                "id": c.id,
                "name": c.name,
                "join_code": c.join_code if c.teacher_id == user.id else None,
                "assignments": [
                    {
                        "id": a.id,
                        "title": a.title,
                        "problem_id": a.problem_id,
                        "due_at": a.due_at.isoformat() + "Z" if a.due_at else None,
                        "completed": db.query(Attempt)
                        .filter_by(
                            user_id=user.id, problem_id=a.problem_id, is_solved=True
                        )
                        .first()
                        is not None,
                    }
                    for a in assignments
                ],
            }
        )
    return result


@router.post("", status_code=201)
def create(
    payload: ClassCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_teacher),
):
    if not payload.name.strip():
        raise HTTPException(422, "Name cannot be blank")
    c = Classroom(
        id=secrets.token_hex(16),
        teacher_id=user.id,
        name=payload.name.strip(),
        join_code=secrets.token_urlsafe(9),
    )
    db.add(c)
    db.commit()
    return {"id": c.id, "name": c.name, "join_code": c.join_code}


@router.post("/join")
def join(
    payload: Join, db: Session = Depends(get_db), user: User = Depends(current_user)
):
    if user.role != "learner":
        raise HTTPException(403, "Use a learner account to join a class")
    c = db.query(Classroom).filter_by(join_code=payload.code.strip()).first()
    if not c:
        raise HTTPException(404, "Join code not found")
    if not db.query(Membership).filter_by(classroom_id=c.id, user_id=user.id).first():
        db.add(Membership(classroom_id=c.id, user_id=user.id))
        db.commit()
    return {"status": "joined", "name": c.name}


@router.post("/{class_id}/assignments", status_code=201)
def assign(
    class_id: str,
    payload: Assign,
    db: Session = Depends(get_db),
    user: User = Depends(require_teacher),
):
    owned(db, user, class_id)
    accessible_problem(db, user, payload.problem_id)
    due = payload.due_at
    if due and due.tzinfo:
        due = due.astimezone(timezone.utc).replace(tzinfo=None)
    assignment = Assignment(
        classroom_id=class_id,
        problem_id=payload.problem_id,
        title=payload.title,
        due_at=due,
    )
    db.add(assignment)
    db.commit()
    return {"id": assignment.id}


@router.delete("/{class_id}/assignments/{assignment_id}")
def remove(
    class_id: str,
    assignment_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_teacher),
):
    owned(db, user, class_id)
    a = db.query(Assignment).filter_by(id=assignment_id, classroom_id=class_id).first()
    if not a:
        raise HTTPException(404, "Assignment not found")
    db.delete(a)
    db.commit()
    return {"status": "removed"}


@router.get("/{class_id}/dashboard")
def dashboard(
    class_id: str, db: Session = Depends(get_db), user: User = Depends(require_teacher)
):
    c = owned(db, user, class_id)
    assignments = db.query(Assignment).filter_by(classroom_id=c.id).all()
    ids = {a.problem_id for a in assignments}
    learners = (
        db.query(User)
        .join(Membership, User.id == Membership.user_id)
        .filter(Membership.classroom_id == c.id)
        .all()
    )
    rows, difficulties = [], {}
    for learner in learners:
        # Class dashboard only includes evidence for this class's assigned problems.
        attempts = (
            db.query(Attempt)
            .filter(Attempt.user_id == learner.id, Attempt.problem_id.in_(ids))
            .all()
        )
        solved = {a.problem_id for a in attempts if a.is_solved}
        for a in attempts:
            if not a.is_solved:
                category = a.bug_category or "logical_error"
                difficulties[category] = difficulties.get(category, 0) + 1
        rows.append(
            {
                "name": learner.display_name,
                "completed": sum(a.problem_id in solved for a in assignments),
                "assigned": len(assignments),
                "attempts": len(attempts),
                "hints_used": sum(a.hints_used for a in attempts),
            }
        )
    return {
        "name": c.name,
        "students": rows,
        "difficulties": [
            {"category": k, "count": v}
            for k, v in sorted(difficulties.items(), key=lambda x: -x[1])
        ],
    }
