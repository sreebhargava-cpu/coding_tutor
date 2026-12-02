"""HTTP-level tests. Every test uses a fresh temporary database, never the user's data."""

import os
import sys
from uuid import uuid4
from datetime import datetime, timedelta
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.schema import CreateSchema, DropSchema
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import main
from app.database import Base, get_db, create_database_engine
from app.models import LoginSession, MistakeNote
from app.time_utils import utcnow


@pytest.fixture(params=["sqlite"] + (["postgresql"] if os.getenv("TEST_POSTGRES_URL") else []))
def client(request, tmp_path, monkeypatch):
    admin = None
    schema = None
    if request.param == "postgresql":
        admin = create_database_engine(os.environ["TEST_POSTGRES_URL"])
        schema = "tutor_test_" + uuid4().hex
        with admin.begin() as connection:
            connection.execute(CreateSchema(schema))
        # Every ORM table stays inside a new disposable schema; never touch public data.
        engine = admin.execution_options(schema_translate_map={None: schema})
    else:
        engine = create_engine(
            f"sqlite:///{tmp_path / 'test.db'}", connect_args={"check_same_thread": False}
        )
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(main, "SessionLocal", factory)
    monkeypatch.setattr(main.settings, "GEMINI_API_KEY", "")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    def override():
        with factory() as db:
            yield db

    main.app.dependency_overrides[get_db] = override
    try:
        with TestClient(main.app) as c:
            c.factory = factory
            yield c
    finally:
        main.app.dependency_overrides.clear()
        engine.dispose()
        if admin is not None:
            try:
                with admin.begin() as connection:
                    connection.execute(DropSchema(schema, cascade=True))
            finally:
                admin.dispose()


def account(client, name="alice", role="learner"):
    response = client.post(
        "/api/auth/register",
        json={
            "username": name,
            "display_name": name.title(),
            "password": "strong-password-123",
            "role": role,
        },
    )
    assert response.status_code == 201, response.text
    return {"Authorization": "Bearer " + response.json()["token"]}


def attempt(client, headers, passed=False, hints=0, problem="p1_celsius_to_fahrenheit"):
    p = client.get("/api/problems/" + problem, headers=headers).json()
    return client.post(
        "/api/progress/attempt",
        headers=headers,
        json={
            "problem_id": problem,
            "code": "def celsius_to_fahrenheit(celsius):\n    return celsius * 9 / 5 + 32",
            "status": "passed" if passed else "wrong_answer",
            "passed_tests": len(p["test_cases"]) if passed else 0,
            "total_tests": len(p["test_cases"]),
            "hints_used": hints,
            "bug_category": "logical_error",
        },
    )


def test_auth_sessions_and_validation(client):
    assert client.get("/api/problems").status_code == 401
    h = account(client)
    assert client.get("/api/auth/me", headers=h).json()["username"] == "alice"
    assert (
        client.post(
            "/api/auth/register",
            json={
                "username": "alice",
                "display_name": "A",
                "password": "strong-password-123",
            },
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/auth/login", json={"username": "alice", "password": "wrong-password"}
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/auth/login",
            json={"username": "ALICE", "password": "strong-password-123"},
        ).status_code
        == 200
    )
    assert client.post("/api/auth/logout", headers=h).status_code == 200
    assert client.get("/api/auth/me", headers=h).status_code == 401


def test_session_expiry(client):
    h = account(client)
    with client.factory() as db:
        db.query(LoginSession).update({"expires_at": utcnow() - timedelta(seconds=1)})
        db.commit()
    assert client.get("/api/progress/summary", headers=h).status_code == 401


def test_catalog_counts_failed_and_solved_attempts_per_learner(client):
    learner = account(client)
    other = account(client, "other")
    assert attempt(client, learner).status_code == 200
    assert attempt(client, learner, True).status_code == 200
    response = client.get("/api/problems", headers=learner)
    assert response.status_code == 200, response.text
    catalog = response.json()
    assert len(catalog) == 200
    first = next(p for p in catalog if p["id"] == "p1_celsius_to_fahrenheit")
    assert first["is_solved"] is True and first["attempt_count"] == 2
    other_first = next(p for p in client.get("/api/problems", headers=other).json()
                       if p["id"] == first["id"])
    assert other_first["is_solved"] is False and other_first["attempt_count"] == 0


def test_restart_seeding_preserves_saved_learner_work(client):
    learner = account(client)
    assert attempt(client, learner, True).status_code == 200
    main.seed_database()
    main.seed_database()
    catalog = client.get("/api/problems", headers=learner).json()
    assert len(catalog) == 200
    first = next(p for p in catalog if p["id"] == "p1_celsius_to_fahrenheit")
    assert first["is_solved"] is True and first["attempt_count"] == 1
    assert len(client.get("/api/progress/attempts", headers=learner).json()) == 1


def test_progress_isolation_reset_and_notebook(client):
    a, b = account(client), account(client, "bob")
    assert attempt(client, a).status_code == 200
    assert (
        attempt(client, b).status_code == 200
    )  # same weakness category can belong to different users
    note = client.get("/api/learning/notebook", headers=a).json()[0]
    assert note["due"] is True
    assert (
        client.patch(
            f"/api/learning/notebook/{note['id']}",
            headers=b,
            json={"note": "intrusion"},
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/learning/notebook/{note['id']}",
            headers=a,
            json={"note": "Remember conversion order"},
        ).status_code
        == 200
    )
    assert attempt(client, a, True).status_code == 200
    note = client.get("/api/learning/notebook", headers=a).json()[0]
    assert (
        note["review_count"] == 1
        and not note["due"]
        and note["note"] == "Remember conversion order"
    )
    assert client.get("/api/progress/summary", headers=a).json()["problems_solved"] == 1
    assert client.get("/api/progress/summary", headers=b).json()["problems_solved"] == 0
    assert client.post("/api/progress/reset", headers=a).status_code == 200
    assert client.get("/api/progress/attempts", headers=a).json() == []
    assert len(client.get("/api/progress/attempts", headers=b).json()) == 1
    assert len(client.get("/api/learning/notebook", headers=b).json()) == 1


def test_attempt_validation_history_reflection(client):
    a, b = account(client), account(client, "bob")
    bad = {
        "problem_id": "p1_celsius_to_fahrenheit",
        "code": "",
        "status": "passed",
        "passed_tests": 0,
        "total_tests": 0,
    }
    assert client.post("/api/progress/attempt", headers=a, json=bad).status_code == 422
    bad["status"] = "made_up"
    assert client.post("/api/progress/attempt", headers=a, json=bad).status_code == 422
    r = attempt(client, a)
    id = r.json()["attempt_id"]
    assert (
        client.patch(
            f"/api/progress/attempts/{id}", headers=b, json={"reflection": "no"}
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/progress/attempts/{id}",
            headers=a,
            json={"reflection": "Fixed my formula"},
        ).status_code
        == 200
    )
    assert (
        client.get("/api/progress/attempts", headers=a).json()[0]["reflection"]
        == "Fixed my formula"
    )


def test_mastery_hint_penalty_and_recommendations(client):
    a, b = account(client), account(client, "bob")
    attempt(client, a, True, hints=0)
    attempt(client, b, True, hints=3)
    pa = client.get("/api/learning/path", headers=a).json()
    pb = client.get("/api/learning/path", headers=b).json()
    assert pa["recommendations"]
    ca = next(m for m in pa["mastery"] if m["attempts"])
    cb = next(m for m in pb["mastery"] if m["attempts"])
    assert ca["score"] > cb["score"]
    assert ca["level"] != "Mastered"  # a single problem is insufficient evidence
    attempt(client, a)
    path = client.get("/api/learning/path", headers=a).json()
    assert path["reviews_due"] == 1
    assert path["recommendations"][0]["id"] == "p1_celsius_to_fahrenheit"


def test_quality_and_offline_hints(client):
    h = account(client)
    payload = {"problem_id": "p1_celsius_to_fahrenheit", "code": "def answer(:"}
    q = client.post("/api/tutor/code-quality", headers=h, json=payload).json()
    assert q["score"] == 0 and q["source"] == "AST analysis" and q["findings"]
    payload["code"] = "def answer(value):\n    return value + 1"
    q = client.post("/api/tutor/code-quality", headers=h, json=payload).json()
    assert q["score"] == sum(q["rubric"].values())
    assert "correctness" in q["readability_feedback"]
    for level in (1, 2, 3):
        r = client.post(
            "/api/tutor/hint", headers=h, json={**payload, "current_hint_level": level}
        )
        assert (
            r.status_code == 200
            and r.json()["hint_level"] == level
            and not r.json()["should_reveal_solution"]
        )
    assert (
        client.post(
            "/api/tutor/hint", headers=h, json={**payload, "current_hint_level": 4}
        ).status_code
        == 422
    )


def test_predictions_answers_not_disclosed_before_submit(client):
    h = account(client)
    quizzes = client.get("/api/learning/predictions", headers=h).json()
    assert len(quizzes) >= 5 and all("answer" not in q for q in quizzes)
    assert client.post(
        "/api/learning/predictions/loop", headers=h, json={"answer": "6"}
    ).json()["correct"]
    assert not client.post(
        "/api/learning/predictions/loop", headers=h, json={"answer": "7"}
    ).json()["correct"]


def test_classes_authorization_assignments_and_reporting(client):
    teacher = account(client, "teacher", "teacher")
    other = account(client, "otherteacher", "teacher")
    learner = account(client, "learner")
    outsider = account(client, "outsider")
    assert (
        client.post("/api/classes", headers=learner, json={"name": "no"}).status_code
        == 403
    )
    c = client.post("/api/classes", headers=teacher, json={"name": "Python 101"}).json()
    id = c["id"]
    assert client.get(f"/api/classes/{id}/dashboard", headers=other).status_code == 404
    assert (
        client.get(f"/api/classes/{id}/dashboard", headers=learner).status_code == 403
    )
    assert (
        client.post(
            "/api/classes/join", headers=learner, json={"code": c["join_code"]}
        ).status_code
        == 200
    )
    assert client.get("/api/classes", headers=outsider).json() == []
    a = client.post(
        f"/api/classes/{id}/assignments",
        headers=teacher,
        json={
            "problem_id": "p1_celsius_to_fahrenheit",
            "title": "Conversions",
            "due_at": "2030-01-01T09:00:00+05:30",
        },
    )
    assert a.status_code == 201
    attempt(client, learner, True)
    report = client.get(f"/api/classes/{id}/dashboard", headers=teacher).json()
    assert len(report["students"]) == 1 and report["students"][0]["completed"] == 1
    assert client.get("/api/classes", headers=learner).json()[0]["assignments"][0][
        "completed"
    ]
    assert (
        client.delete(
            f"/api/classes/{id}/assignments/{a.json()['id']}", headers=other
        ).status_code
        == 404
    )


def test_custom_problem_ownership_and_class_sharing(client):
    t, a, b = (
        account(client, "teacher", "teacher"),
        account(client),
        account(client, "bob"),
    )
    payload = {
        "title": "Custom addition",
        "description": "Add one",
        "category": "Variables",
        "learning_objective": "Addition",
        "starter_code": "def plus(n):\n    pass",
        "function_name": "plus",
        "test_cases": [{"input": [1], "expected": 2}],
    }
    r = client.post("/api/problems/custom/save", headers=t, json=payload)
    assert r.status_code == 200, r.text
    id = r.json()["id"]
    assert client.get(f"/api/problems/{id}", headers=a).status_code == 404
    c = client.post("/api/classes", headers=t, json={"name": "Custom class"}).json()
    client.post("/api/classes/join", headers=a, json={"code": c["join_code"]})
    client.post(
        f"/api/classes/{c['id']}/assignments",
        headers=t,
        json={"problem_id": id, "title": "Practice"},
    )
    assert client.get(f"/api/problems/{id}", headers=a).status_code == 200
    assert client.get(f"/api/problems/{id}", headers=b).status_code == 404
    assert client.delete(f"/api/problems/{id}", headers=a).status_code == 403
    assert client.delete(f"/api/problems/{id}", headers=t).status_code == 409


def test_legacy_migration_preserves_data(tmp_path):
    from app.migrations import migrate

    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE problems (id TEXT PRIMARY KEY)"))
        conn.execute(text("CREATE TABLE attempts (id INTEGER PRIMARY KEY)"))
        conn.execute(text("CREATE TABLE tutor_interactions (id INTEGER PRIMARY KEY)"))
        conn.execute(
            text(
                "CREATE TABLE weaknesses (id INTEGER PRIMARY KEY, category TEXT UNIQUE, display_name TEXT, mistake_count INTEGER, last_occurred DATETIME)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO weaknesses VALUES (1,'loops','Loops',3,CURRENT_TIMESTAMP)"
            )
        )
    migrate(engine)
    migrate(engine)
    with engine.connect() as conn:
        assert conn.execute(
            text("SELECT user_id, mistake_count FROM weaknesses")
        ).one() == ("legacy", 3)
        conn.execute(
            text(
                "INSERT INTO weaknesses (user_id,category,display_name) VALUES ('alice','loops','Loops')"
            )
        )
    engine.dispose()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
