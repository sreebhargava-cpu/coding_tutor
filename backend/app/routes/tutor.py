import json
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Weakness, TutorInteraction, User
from ..auth import current_user, accessible_problem
from ..schemas import (
    HintRequest,
    HintResponse,
    ExplainErrorRequest,
    ExplainErrorResponse,
    ExplainConceptRequest,
    ExplainConceptResponse,
    CodeQualityRequest,
    CodeQualityResponse,
    EdgeCaseRequest,
    EdgeCaseResponse,
)
from ..ai_service import (
    generate_socratic_hint,
    explain_runtime_error,
    explain_concept_in_context,
    stream_explain_concept,
    coach_code_quality,
    generate_edge_case_challenges,
    get_gemini_client,
)

router = APIRouter(prefix="/api/tutor", tags=["Tutor"])


def _record_interaction(
    db: Session,
    user_id: str,
    problem_id: str,
    interaction_type: str,
    student_code: str,
    response_payload: dict,
    hint_level: int = None,
) -> None:
    interaction = TutorInteraction(
        user_id=user_id,
        problem_id=problem_id or "general",
        interaction_type=interaction_type,
        hint_level=hint_level,
        student_code=student_code or "",
        ai_response=json.dumps(response_payload),
    )
    db.add(interaction)
    db.commit()


@router.post("/hint", response_model=HintResponse)
def get_socratic_hint(
    payload: HintRequest,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    problem = accessible_problem(db, user, payload.problem_id)
    if not problem:
        raise HTTPException(status_code=404, detail="Problem not found")

    weaknesses = (
        db.query(Weakness)
        .filter(Weakness.user_id == user.id)
        .order_by(Weakness.mistake_count.desc())
        .limit(3)
        .all()
    )
    weakness_names = [w.category for w in weaknesses]
    exec_dict = payload.execution_result.model_dump() if payload.execution_result else None

    gemini_client = get_gemini_client()
    if not gemini_client:
        stored_hints = json.loads(problem.hints) if problem.hints else []
        if stored_hints and getattr(problem, "is_preset", True):
            level = max(1, min(3, payload.current_hint_level))
            hint_idx = level - 1
            hint_text = stored_hints[hint_idx] if hint_idx < len(stored_hints) else stored_hints[-1]
            titles = {1: "Curated Nudge", 2: "Focused Direction", 3: "Specific Clue"}
            response = HintResponse(
                bug_category="preset_curated",
                hint_level=level,
                hint_title=titles.get(level, f"Curated Hint {level}"),
                socratic_question="Have you considered how this step relates to the problem rules?",
                hint_body=hint_text,
                targeted_line=None,
                should_reveal_solution=False,
                next_hint_available=(level < len(stored_hints)),
                source="preset_curated",
                is_fallback=True,
                fallback_reason="Gemini API is offline; showing curated problem hint.",
            )
        else:
            raise HTTPException(
                status_code=503,
                detail="AI Tutoring is currently offline. AI-generated coaching is unavailable for custom problems without Gemini connection.",
            )
    else:
        response = generate_socratic_hint(
            problem_title=problem.title,
            problem_desc=problem.description,
            learning_obj=problem.learning_objective,
            student_code=payload.code,
            execution_result=exec_dict,
            hint_level=payload.current_hint_level,
            previous_hints=payload.previous_hints,
            student_weaknesses=weakness_names,
        )

    _record_interaction(
        db,
        user.id,
        payload.problem_id,
        "hint",
        payload.code,
        response.model_dump(),
        hint_level=response.hint_level,
    )
    return response


@router.post("/explain-error", response_model=ExplainErrorResponse)
def explain_error(
    payload: ExplainErrorRequest,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    problem = accessible_problem(db, user, payload.problem_id)
    problem_title = problem.title if problem else "Python Problem"

    response = explain_runtime_error(
        problem_title=problem_title,
        student_code=payload.code,
        error_type=payload.error_type,
        error_message=payload.error_message,
        error_line=payload.error_line,
        traceback_text=payload.traceback,
    )

    _record_interaction(
        db,
        user.id,
        payload.problem_id,
        "explain_error",
        payload.code,
        response.model_dump(),
    )
    return response


@router.post("/explain-concept", response_model=ExplainConceptResponse)
def explain_concept(
    payload: ExplainConceptRequest,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    problem = accessible_problem(db, user, payload.problem_id) if payload.problem_id else None
    problem_title = problem.title if problem else None

    response = explain_concept_in_context(
        problem_title=problem_title,
        student_code=payload.code,
        selected_text=payload.selected_text,
        concept_name=payload.concept_name,
        question=payload.question,
        conversation_history=payload.conversation_history,
    )

    _record_interaction(
        db,
        user.id,
        payload.problem_id or "general",
        "explain_concept",
        payload.code,
        response.model_dump(),
    )
    return response


@router.post("/explain-concept/stream")
def explain_concept_stream(
    payload: ExplainConceptRequest,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    problem = accessible_problem(db, user, payload.problem_id) if payload.problem_id else None
    problem_title = problem.title if problem else None

    def event_generator():
        final_payload = None
        for item in stream_explain_concept(
            problem_title=problem_title,
            student_code=payload.code,
            selected_text=payload.selected_text,
            concept_name=payload.concept_name,
            question=payload.question,
            conversation_history=payload.conversation_history,
        ):
            if item.get("event") == "done":
                final_payload = item.get("response")
            yield f"data: {json.dumps(item)}\n\n"

        if final_payload:
            try:
                _record_interaction(
                    db,
                    user.id,
                    payload.problem_id or "general",
                    "explain_concept",
                    payload.code,
                    final_payload,
                )
            except Exception:
                db.rollback()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/code-quality", response_model=CodeQualityResponse)
def get_code_quality(
    payload: CodeQualityRequest,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    problem = accessible_problem(db, user, payload.problem_id)
    problem_title = problem.title if problem else "Python Problem"

    response = coach_code_quality(
        problem_title=problem_title,
        student_code=payload.code,
    )

    _record_interaction(
        db,
        user.id,
        payload.problem_id,
        "quality",
        payload.code,
        response.model_dump(),
    )
    return response


@router.post("/edge-cases", response_model=EdgeCaseResponse)
def get_edge_cases(
    payload: EdgeCaseRequest,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    problem = accessible_problem(db, user, payload.problem_id)
    problem_title = problem.title if problem else "Python Problem"
    predefined = json.loads(problem.edge_cases) if (problem and problem.edge_cases) else None

    response = generate_edge_case_challenges(
        problem_title=problem_title,
        student_code=payload.code,
        predefined_edge_cases=predefined,
    )

    _record_interaction(
        db,
        user.id,
        payload.problem_id,
        "edge_case",
        payload.code,
        response.model_dump(),
    )
    return response
