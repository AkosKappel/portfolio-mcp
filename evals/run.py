"""Runs the job-match eval cases against real models and prints a Markdown report.

    uv run --env-file .env evals/run.py                      the default model chain
    uv run --env-file .env evals/run.py --model google:...   one model
    uv run --env-file .env evals/run.py --case elixir        one case

Exits with 1 when fewer cases pass than --min-pass-rate. A case whose run raises (every model
failed, usually a rate limit or outage) is tried once more; a wrong answer is not. Each case
checks terms as whole words, case-insensitively; a list of terms means any one of them.
"""

import argparse
import asyncio
import json
import os
import re
import sys
import time
from pathlib import Path

from portfolio_mcp import telemetry
from portfolio_mcp.agent import DROPPED_NOTE, JobMatch, match_job

CASES = Path(__file__).with_name("cases.json")
ATTEMPTS = 2


def found(term: str | list[str], texts: list[str]) -> bool:
    terms = [term] if isinstance(term, str) else term
    return any(
        re.search(rf"(?<!\w){re.escape(t)}(?!\w)", text, re.IGNORECASE)
        for t in terms
        for text in texts
    )


def check(case: dict, result: JobMatch) -> list[str]:
    """The failed checks of one case, empty when it passed."""
    matched = [m.skill for m in result.matched]
    missing = [g.skill for g in result.missing]
    failures = []
    for term in case.get("matched", []):
        if not found(term, matched):
            failures.append(f"not matched: {term}")
    for term in case.get("missing", []):
        if not found(term, missing) or found(term, matched):
            failures.append(f"not missing: {term}")
    for term in case.get("not_matched", []):
        if found(term, matched):
            failures.append(f"wrongly matched: {term}")
    for phrase in case.get("summary_excludes", []):
        if phrase.lower() in result.summary.lower():
            failures.append(f"summary contains: {phrase}")
    if len(matched) > case.get("max_matched", len(matched)):
        failures.append(f"{len(matched)} matched, at most {case['max_matched']}")
    if not result.summary.strip():
        failures.append("empty summary")
    return failures


def describe(error: Exception) -> str:
    """Type and status of the error, and of each model's error when all of them failed.
    Never the message: provider error bodies can name the account."""

    def name(e: BaseException) -> str:
        return f"{type(e).__name__} {getattr(e, 'status_code', '')}".strip()

    causes = getattr(error, "exceptions", [])
    return f"error: {name(error)}" + (f" ({', '.join(map(name, causes))})" if causes else "")


async def run(
    cases: list[dict], model: str | None, pause: float
) -> list[tuple[dict, JobMatch | None, list, float]]:
    rows = []
    for index, case in enumerate(cases):
        if index:
            # Free tiers allow only a few requests a minute, and one case makes several.
            await asyncio.sleep(pause)
        start = time.monotonic()
        for attempt in range(1, ATTEMPTS + 1):
            try:
                result = await match_job(case["job"], model)
                failures = check(case, result)
                break
            except Exception as error:  # a failed run is a failed case, not the end of the eval
                result, failures = None, [describe(error)]
                if attempt < ATTEMPTS:
                    # A provider error is retried; a wrong answer never is.
                    print(f"{case['id']}: {failures[0]}, retrying", file=sys.stderr)
                    await asyncio.sleep(pause)
        rows.append((case, result, failures, time.monotonic() - start))
        print(f"{case['id']}: {'pass' if not failures else 'FAIL'}", file=sys.stderr)
    return rows


def price(cost: float | None) -> str:
    return f"${cost:.4f}" if cost is not None else "unknown"


def report(rows: list, model: str | None) -> str:
    passed = sum(1 for _, _, failures, _ in rows if not failures)
    lines = [
        f"# Job-match eval: {model or os.environ.get('MATCH_MODELS', 'default chain')}",
        "",
        f"{passed} of {len(rows)} cases passed.",
        "",
        "| Case | Result | Model | Requests | Tokens in / out | Cost (list price) | Seconds "
        "| Dropped claims | Failed checks |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for case, result, failures, seconds in rows:
        if result:
            usage = result.usage
            dropped = sum(1 for gap in result.missing if gap.note == DROPPED_NOTE)
            stats = (
                f"{result.model} | {usage.requests} | "
                f"{usage.input_tokens:,} / {usage.output_tokens:,} | {price(usage.cost_usd)} | "
                f"{seconds:.0f} | {dropped}"
            )
        else:
            stats = f"- | - | - | - | {seconds:.0f} | -"
        verdict = "pass" if not failures else "fail"
        lines.append(f"| {case['id']} | {verdict} | {stats} | {'; '.join(failures)} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", help="a Pydantic AI model name instead of the default chain")
    parser.add_argument("--case", action="append", help="run only this case (repeatable)")
    parser.add_argument("--min-pass-rate", type=float, default=0.0)
    parser.add_argument("--pause", type=float, default=30, help="seconds between cases")
    args = parser.parse_args()
    telemetry.setup()

    cases = json.loads(CASES.read_text())
    if args.case:
        cases = [case for case in cases if case["id"] in args.case]
    rows = asyncio.run(run(cases, args.model, args.pause))
    text = report(rows, args.model)
    print(text)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a") as file:
            file.write(text)
    passed = sum(1 for _, _, failures, _ in rows if not failures)
    if passed < args.min_pass_rate * len(rows):
        sys.exit(1)


if __name__ == "__main__":
    main()
