# 0002: Job-match evals run weekly in CI

*Status: Accepted · Date: 2026-12-11*

## Context

The job-match agent needs an eval suite as a quality gate. A run calls real models: nine cases of several requests each, on free tiers whose quota the public `/match` endpoint (and portfolio-assistant, which uses the same accounts) also needs.

## Options

- **On every push:** catches a regression in the commit that caused it, but spends quota on commits that do not touch the agent, and fails on provider outages.
- **Weekly and on demand:** a scheduled run on Sunday evening plus `workflow_dispatch` before a prompt or model change is merged.
- **Locally only, reports committed** (as paragraf does): no CI secrets, but nothing notices when a provider changes a model.

## Decision

Weekly and on demand (`.github/workflows/eval.yml`), with the report in the run summary and a gate of 80 % of cases. The checks are deterministic (terms in the matched and missing lists, injected claims absent), so no judge model spends quota. The parts that need no model (the case file, the checks, the citation filter) are unit tests on every push.

## Consequences

- A prompt change is checked by running the eval before merging; the weekly run catches drift in the providers' models.
- `GROQ_API_KEY` and `GEMINI_API_KEY` must be repository secrets.
- A case whose run raises because every model failed (a rate limit or outage) is tried once more after the pause, as portfolio-assistant's eval does. A wrong answer is never retried, so the gate still measures the models. Added 2026-12-14, after the first scheduled run lost a case to a provider error on top of a model's miss.
