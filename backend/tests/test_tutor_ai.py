"""Focused unit and HTTP tests for AI Coding Tutor refinements."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import main, ai_service
from app.database import get_db


@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'tutor_test.db'}", connect_args={"check_same_thread": False}
    )
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(main, "SessionLocal", factory)
    monkeypatch.setattr(main.settings, "GEMINI_API_KEY", "")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(ai_service, "_gemini_client", None)
    monkeypatch.setattr(ai_service, "_gemini_client_key", None)

    def override():
        with factory() as db:
            yield db

    main.app.dependency_overrides[get_db] = override
    with TestClient(main.app) as c:
        yield c
    main.app.dependency_overrides.clear()
    engine.dispose()


def auth_headers(client, username="tutor_learner"):
    r = client.post(
        "/api/auth/register",
        json={
            "username": username,
            "display_name": "Learner",
            "password": "strong-password-123",
            "role": "learner",
        },
    )
    assert r.status_code == 201, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


# ------------------------------------------------------------------------------
# 1. Gemini Reliability, Prompt Size & Error Handling
# ------------------------------------------------------------------------------

@pytest.mark.parametrize(
    "model,legacy",
    [
        ("gemini-2.5-flash", True),
        ("gemini-2.5-flash-lite", True),
        ("gemini-3.5-flash-lite", False),
        ("models/gemini-3.5-flash-lite", False),
    ],
)
def test_generation_parameters_match_model_family(monkeypatch, model, legacy):
    monkeypatch.setattr(ai_service, "_resolve_model", lambda: model)
    config = ai_service._build_generation_config(
        system_instruction="Return JSON", temperature=0.25,
        max_output_tokens=300, expect_json=True,
    )
    assert config.system_instruction == "Return JSON"
    assert config.response_mime_type == "application/json"
    assert config.max_output_tokens == 300
    assert (config.temperature is not None) is legacy
    assert (config.thinking_config is not None) is legacy


def test_gemini_retries_and_transparent_fallback(monkeypatch):
    calls = []

    class FakeModels:
        def generate_content(self, model, contents, config):
            calls.append((model, contents, config))
            raise RuntimeError("503 UNAVAILABLE: high demand")

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(ai_service, "get_gemini_client", lambda: FakeClient())
    monkeypatch.setattr(ai_service.settings, "GEMINI_MAX_RETRIES", 2)
    monkeypatch.setattr(ai_service.time, "sleep", lambda _: None)

    huge_desc = "A" * 4000
    huge_exec = {
        "status": "wrong_answer",
        "passed_tests": 0,
        "total_tests": 20,
        "test_results": [
            {"test_index": i, "input_str": f"[{i}]", "expected_str": str(i), "actual_str": "0", "passed": False}
            for i in range(20)
        ],
    }

    hint = ai_service.generate_socratic_hint(
        problem_title="Test Problem",
        problem_desc=huge_desc,
        learning_obj="Loops",
        student_code="def solve(x):\n    return 0",
        execution_result=huge_exec,
        hint_level=1,
        previous_hints=[],
    )

    assert len(calls) == 2  # bounded retry
    assert len(calls[0][1]) < 1500  # bloated desc & test_results were compacted
    assert hint.is_fallback is True
    assert hint.source == "fallback"
    assert "503" in (hint.fallback_reason or "")
    assert hint.should_reveal_solution is False


def test_gemini_non_retryable_auth_error_stops_immediately(monkeypatch):
    calls = 0

    class FakeModels:
        def generate_content(self, **kwargs):
            nonlocal calls
            calls += 1
            raise RuntimeError("401 API_KEY_INVALID")

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(ai_service, "get_gemini_client", lambda: FakeClient())
    res = ai_service.call_gemini_detailed("hello")
    assert calls == 1
    assert res.text is None
    assert "authentication failed" in (res.error_reason or "").lower()


def test_gemini_config_fallback_on_400(monkeypatch):
    seen_configs = []

    class FakeModels:
        def generate_content(self, model, contents, config):
            seen_configs.append(config)
            if len(seen_configs) == 1:
                raise RuntimeError("400 INVALID_ARGUMENT: thinking_config is not supported")
            return SimpleNamespace(text='{"bug_category": "loops", "hint_title": "Check Loop", "socratic_question": "Where does i start?", "hint_body": "Trace the range bounds.", "targeted_line": 2}')

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(ai_service, "get_gemini_client", lambda: FakeClient())
    hint = ai_service.generate_socratic_hint(
        problem_title="Loop Sum",
        problem_desc="Sum 1..n",
        learning_obj="Loops",
        student_code="def s(n):\n    for i in range(n):\n        pass",
        execution_result={"status": "wrong_answer"},
        hint_level=2,
        previous_hints=[],
    )
    assert len(seen_configs) == 2
    assert hint.source == "gemini"
    assert hint.is_fallback is False
    assert hint.targeted_line == 2
    assert hint.socratic_question == "Where does i start?"


# ------------------------------------------------------------------------------
# 2. Code Quality Review Rubric & Accuracy
# ------------------------------------------------------------------------------

def test_code_quality_rubric_distinguishes_poor_stub_and_clean_code(client):
    h = auth_headers(client, "qual_user")

    empty_q = client.post("/api/tutor/code-quality", headers=h, json={"problem_id": "p1_celsius_to_fahrenheit", "code": "   "}).json()
    assert empty_q["score"] == 0
    assert empty_q["findings"]

    stub_q = client.post(
        "/api/tutor/code-quality",
        headers=h,
        json={"problem_id": "p1_celsius_to_fahrenheit", "code": "def celsius_to_fahrenheit(c):\n    pass"},
    ).json()
    assert stub_q["score"] <= 50
    assert any("placeholder" in f.lower() for f in stub_q["findings"])

    poor_code = (
        "def badFunc(list, items=[]):\n"
        "    unusedVar = 42\n"
        "    try:\n"
        "        if list == True:\n"
        "            return 1\n"
        "            dead = 2\n"
        "    except:\n"
        "        return 0\n"
    )
    poor_q = client.post(
        "/api/tutor/code-quality",
        headers=h,
        json={"problem_id": "p1_celsius_to_fahrenheit", "code": poor_code},
    ).json()
    assert poor_q["score"] == sum(poor_q["rubric"].values())
    assert poor_q["score"] < 65
    assert any("Line 1" in f for f in poor_q["findings"])
    assert any("bare `except:`" in f for f in poor_q["findings"])
    assert any("Unreachable code" in f for f in poor_q["findings"])

    clean_code = (
        "def celsius_to_fahrenheit(celsius):\n"
        "    return celsius * 9 / 5 + 32\n"
    )
    clean_q = client.post(
        "/api/tutor/code-quality",
        headers=h,
        json={"problem_id": "p1_celsius_to_fahrenheit", "code": clean_code},
    ).json()
    assert clean_q["score"] == 100
    assert clean_q["source"] == "AST analysis"
    assert "correctness" in clean_q["readability_feedback"].lower()


def test_code_quality_gemini_first_uses_gemini_score_and_reference_prompt(monkeypatch):
    captured = {}

    class FakeModels:
        def generate_content(self, model, contents, config):
            captured["system_instruction"] = config.system_instruction
            captured["contents"] = contents
            return SimpleNamespace(
                text=json.dumps({
                    "score": 64,
                    "readability_feedback": "The variable `x` is unclear and the nested branch repeats work.",
                    "strengths": ["Handles empty input early."],
                    "improvement_questions": ["Could `x` be renamed to reflect what it accumulates?"],
                    "pythonic_tips": ["Remove the unused temporary variable before returning."],
                })
            )

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(ai_service, "get_gemini_client", lambda: FakeClient())
    q = ai_service.coach_code_quality(
        "Sum Positives",
        "def fn(nums):\n    if not nums:\n        return 0\n    x = 0\n    for n in nums:\n        if n > 0:\n            x += n\n    return x\n",
    )
    assert captured["system_instruction"] == (
        "You are a Senior Python Software Engineer coaching a student. Evaluate code quality, readability, "
        "variable names, excessive nesting, and Pythonic practices. Ask questions rather than rewriting "
        "everything. Return strictly valid JSON."
    )
    assert "Sum Positives" in captured["contents"]
    assert q.score == 64
    assert q.source == "Gemini AI"
    assert q.is_fallback is False
    assert q.rubric == {}
    assert q.strengths == ["Handles empty input early."]


def test_code_quality_falls_back_cleanly_when_gemini_fails(monkeypatch):
    class FakeModels:
        def generate_content(self, **kwargs):
            raise RuntimeError("503 UNAVAILABLE")

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(ai_service, "get_gemini_client", lambda: FakeClient())
    monkeypatch.setattr(ai_service.time, "sleep", lambda _: None)
    q = ai_service.coach_code_quality(
        "Celsius to Fahrenheit",
        "def badFunc(list):\n    return list\n",
    )
    assert q.is_fallback is True
    assert q.source == "AST analysis"
    assert q.score == sum(q.rubric.values())
    assert q.score < 100
    assert "503" in (q.fallback_reason or "")


# ------------------------------------------------------------------------------
# 3. Explain Concept (Broad CS, Follow-Ups, Streaming)
# ------------------------------------------------------------------------------

def test_explain_concept_broad_questions_and_followups(client, monkeypatch):
    h = auth_headers(client, "concept_user")

    # Offline broad CS question without problem_id
    r = client.post(
        "/api/tutor/explain-concept",
        headers=h,
        json={"selected_text": "Explain recursion from scratch", "question": "Explain recursion from scratch"},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["is_fallback"] is True
    assert "Base case" in data["explanation"]
    assert data["follow_up_suggestions"]

    # Stream endpoint offline fallback emits chunk/done cleanly
    s = client.post(
        "/api/tutor/explain-concept/stream",
        headers=h,
        json={"selected_text": "What is dynamic programming?", "question": "What is dynamic programming?"},
    )
    assert s.status_code == 200
    assert "text/event-stream" in s.headers["content-type"]
    assert '"event": "done"' in s.text
    assert "Dynamic Programming" in s.text

    # Mocked Gemini streaming with conversation history
    class FakeModels:
        def generate_content_stream(self, **kwargs):
            yield SimpleNamespace(text="Decorators wrap ")
            yield SimpleNamespace(text="functions cleanly.")

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(ai_service, "get_gemini_client", lambda: FakeClient())
    monkeypatch.setattr(main.settings, "GEMINI_API_KEY", "test-key")
    s2 = client.post(
        "/api/tutor/explain-concept/stream",
        headers=h,
        json={
            "question": "Give an example with functools.wraps",
            "conversation_history": [
                {"role": "student", "content": "Why does Python use decorators?"},
                {"role": "tutor", "content": "Decorators wrap functions."},
            ],
        },
    )
    assert s2.status_code == 200
    assert '"event": "chunk"' in s2.text
    assert "Decorators wrap functions cleanly." in s2.text


# ------------------------------------------------------------------------------
# 4. Explain Error (All 10 Python Exceptions & Malformed Tracebacks)
# ------------------------------------------------------------------------------

@pytest.mark.parametrize(
    "err_type,err_msg,code,err_line,expected_cat",
    [
        ("SyntaxError", "expected ':'", "def f(x)\n    return x", 1, "syntax_error"),
        ("IndentationError", "unexpected indent", "def f(x):\n      return x", 2, "syntax_error"),
        ("NameError", "name 'totl' is not defined", "total = 0\nprint(totl)", 2, "variable_error"),
        ("TypeError", "unsupported operand type(s) for +: 'int' and 'str'", "x = 1 + '2'", 1, "type_error"),
        ("ValueError", "invalid literal for int() with base 10: 'abc'", "n = int('abc')", 1, "type_error"),
        ("IndexError", "list index out of range", "nums = [1, 2]\nprint(nums[2])", 2, "indexing"),
        ("KeyError", "'missing'", "d = {'a': 1}\nprint(d['missing'])", 2, "data_structures"),
        ("AttributeError", "'NoneType' object has no attribute 'append'", "x = [1].sort()\nx.append(2)", 2, "type_error"),
        ("ZeroDivisionError", "division by zero", "avg = total / 0", 1, "edge_case"),
        ("RecursionError", "maximum recursion depth exceeded", "def f(n):\n    return f(n)", 2, "functions"),
    ],
)
def test_explain_error_covers_common_python_exceptions(client, err_type, err_msg, code, err_line, expected_cat):
    h = auth_headers(client, f"err_{err_type.lower()}")
    r = client.post(
        "/api/tutor/explain-error",
        headers=h,
        json={
            "problem_id": "p1_celsius_to_fahrenheit",
            "code": code,
            "error_type": err_type,
            "error_message": err_msg,
            "error_line": err_line,
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["error_type"] == err_type
    assert body["bug_category"] == expected_cat
    assert body["relevant_line"] == err_line
    assert body["code_snippet"]
    assert len(body["debugging_steps"]) >= 1
    assert body["is_fallback"] is True
    assert body["source"] == "local_analyzer"


def test_explain_error_handles_malformed_or_missing_line_and_extracts_traceback(client):
    h = auth_headers(client, "tb_user")
    r = client.post(
        "/api/tutor/explain-error",
        headers=h,
        json={
            "problem_id": "p1_celsius_to_fahrenheit",
            "code": "a = [1, 2]\nprint(a[5])",
            "error_type": "",
            "error_message": "",
            "error_line": None,
            "traceback": 'Traceback (most recent call last):\n  File "<student_code>", line 2, in <module>\nIndexError: list index out of range',
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["error_type"] == "IndexError"
    assert body["relevant_line"] == 2
    assert ">>   2: print(a[5])" in body["code_snippet"]
