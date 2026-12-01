"""Curriculum integrity, reproducibility, independent example anchors and upgrade safety."""

from copy import deepcopy
from pathlib import Path
import ast
import json
import sys
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "backend"))
from curriculum_catalog import CATALOG
from build_curriculum import render_catalog
from app.problems_data import PREDEFINED_PROBLEMS
from app.models import Problem, Attempt
from app import main
from test_api import client, account, attempt

NEW = PREDEFINED_PROBLEMS[30:]


def test_exact_catalog_size_and_preserved_foundation():
    assert len(PREDEFINED_PROBLEMS) == 200
    assert len({p["id"] for p in PREDEFINED_PROBLEMS}) == 200
    assert len({p["title"] for p in PREDEFINED_PROBLEMS}) == 200
    assert [p["order_index"] for p in PREDEFINED_PROBLEMS] == list(range(1, 201))
    assert PREDEFINED_PROBLEMS[0]["id"] == "p1_celsius_to_fahrenheit"
    assert PREDEFINED_PROBLEMS[29]["id"] == "p30_regex_matching"
    assert len({p["category"] for p in NEW}) == 13


def test_generated_catalog_is_reproducible():
    assert NEW == render_catalog()


@pytest.mark.parametrize("problem", NEW, ids=lambda p: p["id"])
def test_each_problem_has_a_runnable_starter_and_unambiguous_contract(problem):
    module = ast.parse(problem["starter_code"])
    fn = next(
        n
        for n in module.body
        if isinstance(n, ast.FunctionDef) and n.name == problem["function_name"]
    )
    assert len(problem["hints"]) == 3 and len(set(problem["hints"])) == 3
    assert len(problem["test_cases"]) >= 5
    assert sum(not c["is_hidden"] for c in problem["test_cases"]) == 2
    assert sum(c["is_hidden"] for c in problem["test_cases"]) >= 3
    assert len(problem["edge_cases"]) >= 3
    assert (
        "### Examples" in problem["description"]
        and "### Constraints" in problem["description"]
    )
    assert (
        len({json.dumps(c["input"], sort_keys=True) for c in problem["test_cases"]})
        >= 4
    )
    example_code = problem["description"].split("```python\n", 1)[1].split("```", 1)[0]
    ast.parse(example_code)
    env = {}
    exec(compile(module, problem["id"], "exec"), env)
    assert callable(env[problem["function_name"]])
    for case in problem["test_cases"]:
        assert len(case["input"]) == len(fn.args.args)
        json.dumps(case, allow_nan=False)
    assert any(
        env[problem["function_name"]](*deepcopy(c["input"])) != c["expected"]
        for c in problem["test_cases"]
    )


@pytest.mark.parametrize("spec", CATALOG, ids=lambda s: s["id"])
def test_reference_oracles_match_fixed_examples_and_published_tests(spec):
    problem = next(p for p in NEW if p["id"] == spec["id"])
    for args, expected in spec["checks"]:
        assert spec["oracle"](*deepcopy(args)) == expected
    for case in problem["test_cases"]:
        assert spec["oracle"](*deepcopy(case["input"])) == case["expected"]


def test_seed_upgrade_adds_only_missing_presets_and_keeps_user_work(client):
    h = account(client)
    assert attempt(client, h, True).status_code == 200
    payload = {
        "title": "My saved question",
        "description": "Return x",
        "learning_objective": "Identity",
        "starter_code": "def identity(x):\n    pass",
        "function_name": "identity",
        "test_cases": [{"input": [2], "expected": 2}],
    }
    custom = client.post("/api/problems/custom/save", headers=h, json=payload).json()[
        "id"
    ]
    with client.factory() as db:
        db.query(Problem).filter(
            Problem.is_preset == True, Problem.order_index > 30
        ).delete()
        db.commit()
        assert db.query(Problem).filter_by(is_preset=True).count() == 30
    main.seed_database()
    with client.factory() as db:
        stale = db.get(Problem, "p31_duplicate_scan")
        stale.title = "Stale preset content"
        stale.test_cases = "[]"
        db.commit()
    main.seed_database()
    with client.factory() as db:
        assert db.query(Problem).filter_by(is_preset=True).count() == 200
        assert db.get(Problem, custom).title == "My saved question"
        assert db.query(Attempt).count() == 1
        assert db.get(Problem, "p31_duplicate_scan").title == NEW[0]["title"]
        assert len(json.loads(db.get(Problem, "p31_duplicate_scan").test_cases)) == 5
    listing = client.get("/api/problems", headers=h).json()
    assert len(listing) == 201
    assert next(p for p in listing if p["id"] == "p1_celsius_to_fahrenheit")[
        "is_solved"
    ]
    for p in NEW:
        detail = client.get("/api/problems/" + p["id"], headers=h)
        assert detail.status_code == 200 and len(detail.json()["test_cases"]) >= 5
