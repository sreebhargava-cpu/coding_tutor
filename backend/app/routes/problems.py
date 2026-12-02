import json
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import case, func
from typing import List
from ..database import get_db
from ..models import Problem, Attempt, User
from ..auth import current_user, visible_problems, accessible_problem
from ..schemas import (
    ProblemSummary,
    ProblemDetail,
    CustomProblemGenerateRequest,
    CustomProblemSaveRequest,
)
from ..ai_service import generate_custom_problem

router = APIRouter(prefix="/api/problems", tags=["Problems"])


@router.get("", response_model=List[ProblemSummary])
def list_problems(db: Session = Depends(get_db), user: User = Depends(current_user)):
    problems = visible_problems(db, user).order_by(Problem.order_index).all()
    # Aggregate once rather than running two extra queries for each of 200 cards.
    stats = {
        problem_id: (attempt_count, bool(solved))
        for problem_id, attempt_count, solved in db.query(
            Attempt.problem_id, func.count(Attempt.id),
            func.max(case((Attempt.is_solved == True, 1), else_=0)),
        )
        .filter(Attempt.user_id == user.id)
        .group_by(Attempt.problem_id)
        .all()
    }
    result = []
    for p in problems:
        attempt_count, solved = stats.get(p.id, (0, False))
        result.append(
            ProblemSummary(
                id=p.id,
                title=p.title,
                difficulty=p.difficulty,
                category=p.category,
                learning_objective=p.learning_objective,
                order_index=p.order_index,
                is_solved=solved,
                attempt_count=attempt_count,
                is_preset=getattr(p, "is_preset", True),
            )
        )
    return result


@router.post("/custom/generate")
def create_custom_problem(
    payload: CustomProblemGenerateRequest, user: User = Depends(current_user)
):
    """Generate a custom coding challenge via Gemini based on natural language prompt."""
    if not payload.description.strip():
        raise HTTPException(
            status_code=400, detail="Description prompt cannot be empty."
        )

    generated = generate_custom_problem(payload.description)
    if not generated:
        raise HTTPException(
            status_code=503,
            detail="AI generation is currently unavailable. Please verify API key configuration or try again.",
        )

    # Assign a temporary preview id
    generated["id"] = f"custom_{uuid.uuid4().hex[:8]}"
    return generated


@router.post("/custom/save")
def save_custom_problem(
    payload: CustomProblemSaveRequest,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """Save a validated custom problem to the library as a first-class challenge."""
    problem_id = f"custom_{uuid.uuid4().hex[:16]}"

    # Determine next order index
    max_order = db.query(Problem).count()

    problem = Problem(
        id=problem_id,
        owner_id=user.id,
        title=payload.title,
        difficulty=payload.difficulty,
        category=payload.category,
        description=payload.description,
        learning_objective=payload.learning_objective,
        starter_code=payload.starter_code,
        function_name=payload.function_name,
        test_cases=json.dumps([tc.model_dump() for tc in payload.test_cases]),
        solution_approach=payload.solution_approach or "",
        edge_cases=json.dumps(payload.edge_cases or []),
        order_index=max_order + 1,
        is_preset=False,
        hints=json.dumps(payload.hints or []),
    )
    db.add(problem)
    db.commit()
    return {"status": "saved", "id": problem.id, "title": problem.title}


@router.delete("/{problem_id}")
def delete_problem(
    problem_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)
):
    """Delete a custom problem. Preset problems cannot be deleted."""
    problem = accessible_problem(db, user, problem_id)
    if not problem:
        raise HTTPException(status_code=404, detail="Problem not found")

    if getattr(problem, "is_preset", True) or problem.owner_id != user.id:
        raise HTTPException(
            status_code=403,
            detail="Preset curriculum problems cannot be deleted. Only custom problems can be deleted.",
        )

    from ..models import Assignment

    if db.query(Assignment).filter(Assignment.problem_id == problem_id).first():
        raise HTTPException(
            409, "Remove classroom assignments before deleting this problem"
        )

    # Delete problem and its cascading attempts
    attempts_count = db.query(Attempt).filter(Attempt.problem_id == problem_id).count()
    db.delete(problem)
    db.commit()

    return {
        "status": "deleted",
        "problem_id": problem_id,
        "deleted_attempts_count": attempts_count,
        "message": f"Custom problem deleted along with its {attempts_count} attempt records.",
    }


@router.get("/{problem_id}", response_model=ProblemDetail)
def get_problem(
    problem_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)
):
    problem = accessible_problem(db, user, problem_id)
    if not problem:
        raise HTTPException(status_code=404, detail="Problem not found")

    solved = (
        db.query(Attempt)
        .filter(
            Attempt.user_id == user.id,
            Attempt.problem_id == problem.id,
            Attempt.is_solved == True,
        )
        .first()
        is not None
    )

    test_cases_data = json.loads(problem.test_cases) if problem.test_cases else []
    edge_cases_data = json.loads(problem.edge_cases) if problem.edge_cases else []
    hints_data = json.loads(problem.hints) if problem.hints else []

    return ProblemDetail(
        id=problem.id,
        title=problem.title,
        difficulty=problem.difficulty,
        category=problem.category,
        description=problem.description,
        learning_objective=problem.learning_objective,
        starter_code=problem.starter_code,
        function_name=problem.function_name,
        test_cases=test_cases_data,
        edge_cases=edge_cases_data,
        hints=hints_data,
        is_preset=getattr(problem, "is_preset", True),
        order_index=problem.order_index,
        is_solved=solved,
    )
