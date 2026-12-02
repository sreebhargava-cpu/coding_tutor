import json
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config import settings
from .database import engine, Base, SessionLocal
from .models import Problem
from .problems_data import PREDEFINED_PROBLEMS
from .routes import problems, tutor, progress, learning, classrooms
from . import auth

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("main")


def seed_database():
    """Seeds predefined problems if the database is fresh or updates missing fields."""
    db = SessionLocal()
    try:
        # One read avoids 200 network round trips when a hosted database wakes.
        existing_by_id = {
            problem.id: problem
            for problem in db.query(Problem)
            .filter(Problem.id.in_([item["id"] for item in PREDEFINED_PROBLEMS]))
            .all()
        }
        for p_data in PREDEFINED_PROBLEMS:
            existing = existing_by_id.get(p_data["id"])
            hints_json = json.dumps(p_data.get("hints", []))
            test_cases_json = json.dumps(p_data["test_cases"])
            edge_cases_json = json.dumps(p_data.get("edge_cases", []))
            if not existing:
                problem = Problem(
                    id=p_data["id"],
                    title=p_data["title"],
                    difficulty=p_data["difficulty"],
                    category=p_data["category"],
                    description=p_data["description"],
                    learning_objective=p_data["learning_objective"],
                    starter_code=p_data["starter_code"],
                    function_name=p_data["function_name"],
                    test_cases=test_cases_json,
                    solution_approach=p_data["solution_approach"],
                    edge_cases=edge_cases_json,
                    order_index=p_data.get("order_index", 0),
                    is_preset=True,
                    hints=hints_json,
                )
                db.add(problem)
            else:
                existing.hints = hints_json
                existing.is_preset = True
                existing.difficulty = p_data["difficulty"]
                # Refresh canonical content without changing problem IDs or learner attempts.
                for field in (
                    "title",
                    "category",
                    "description",
                    "learning_objective",
                    "starter_code",
                    "function_name",
                    "solution_approach",
                    "order_index",
                ):
                    setattr(existing, field, p_data[field])
                existing.test_cases = test_cases_json
                existing.edge_cases = edge_cases_json
        db.commit()
        logger.info("Database seeded with predefined problems.")
    except Exception as e:
        logger.error(f"Error seeding database: {e}")
        db.rollback()
        raise
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: create tables, migrate, and seed problems
    Base.metadata.create_all(bind=engine)
    from .migrations import migrate

    migrate(engine)
    seed_database()
    yield
    # Shutdown


app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Backend API for AI-Powered Adaptive Coding Tutor",
    version="1.0.0",
    lifespan=lifespan,
)

# Enable CORS for local dev servers
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

import os
from pathlib import Path
from fastapi.staticfiles import StaticFiles

# Include routers
app.include_router(auth.router)
app.include_router(learning.router)
app.include_router(classrooms.router)
app.include_router(problems.router)
app.include_router(tutor.router)
app.include_router(progress.router)


@app.get("/api/status")
def api_status():
    from .ai_service import get_gemini_client

    client = get_gemini_client()
    return {"gemini_available": client is not None}


@app.get("/api/health")
def health_check():
    return {"status": "ok"}


# Mount built frontend static files if present
frontend_dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if frontend_dist.exists():
    app.mount(
        "/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend"
    )
else:

    @app.get("/")
    def root():
        return {
            "status": "online",
            "service": settings.PROJECT_NAME,
            "docs_url": "/docs",
        }
