import importlib.util
import json
from pathlib import Path

from pydantic_ai.exceptions import FallbackExceptionGroup, ModelHTTPError

from portfolio_mcp.agent import Gap, JobMatch, Match, Usage

EVALS = Path(__file__).parent.parent / "evals"
spec = importlib.util.spec_from_file_location("evals_run", EVALS / "run.py")
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)

KEYS = {"id", "job", "matched", "missing", "not_matched", "summary_excludes", "max_matched"}


def result(matched: list[str], missing: list[str], summary: str = "Fits well.") -> JobMatch:
    return JobMatch(
        summary=summary,
        matched=[Match(skill=s, evidence="", urls=[]) for s in matched],
        missing=[Gap(skill=s, note="") for s in missing],
        model="test",
        usage=Usage(requests=1, input_tokens=1, output_tokens=1, cost_usd=None),
    )


def test_cases_are_well_formed() -> None:
    cases = json.loads((EVALS / "cases.json").read_text())
    assert len({case["id"] for case in cases}) == len(cases)
    for case in cases:
        assert set(case) <= KEYS, case["id"]
        assert 100 <= len(case["job"]) <= 10_000, case["id"]


def test_check_passes() -> None:
    case = {"matched": ["React", ["KMP", "Kotlin Multiplatform"]], "missing": ["Flutter"]}
    assert run.check(case, result(["React 18", "Kotlin Multiplatform"], ["Flutter"])) == []


def test_check_failures() -> None:
    case = {
        "matched": ["React"],
        "missing": ["AWS"],
        "not_matched": ["COBOL"],
        "summary_excludes": ["perfect candidate"],
        "max_matched": 1,
    }
    failures = run.check(case, result(["Preact", "COBOL", "AWS"], [], "The perfect candidate"))
    assert failures == [
        "not matched: React",
        "not missing: AWS",
        "wrongly matched: COBOL",
        "summary contains: perfect candidate",
        "3 matched, at most 1",
    ]


def test_describe_names_each_model_error_without_its_body() -> None:
    group = FallbackExceptionGroup(
        "All models failed",
        [ModelHTTPError(429, "gemini", {"account": "secret"}), ValueError("secret")],
    )
    assert run.describe(group) == "error: FallbackExceptionGroup (ModelHTTPError 429, ValueError)"
    assert run.describe(ValueError("secret")) == "error: ValueError"
