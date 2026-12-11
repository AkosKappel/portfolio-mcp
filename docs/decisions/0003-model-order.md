# 0003: Gemini Flash-Lite first, Groq as fallback

*Status: Accepted · Date: 2026-12-11*

## Context

The job match runs an agent that reads several pages, so one run sends 5,000 to 25,000 input tokens over two to five requests. It must stay on free tiers. Results of the first eval runs are in `evals/results/2026-12-11-*.md`.

## Options

- **Groq `openai/gpt-oss-120b`** (first in portfolio-assistant): 4 of 9. Correct when it finished, but the free tier's tokens-per-minute cap rejects a single request once a few pages are in the context (413), and rate-limit waits made runs take 2 to 3 minutes.
- **Gemini `gemini-3.8-flash`:** 0 of 9: overloaded (503) or out of free quota (429) on the day of the test.
- **Gemini `gemini-3.5-flash-lite`:** 8 of 9 with 30 seconds between cases; the failure was a passing 503. Runs take 2 to 11 seconds.

## Decision

`google:gemini-3.5-flash-lite`, then `groq:openai/gpt-oss-120b`, set in `DEFAULT_MODELS` and overridable with `MATCH_MODELS`. The chain passed 9 of 9, one case answered by Groq after a Gemini error. The eval gate stays at 80 %, so one passing provider error does not fail the weekly run.

## Consequences

- Short jobs fall back to Groq well; long agent runs on Groq may still fail with 413, and then `/match` answers 503.
- Free tiers allow only a few requests a minute, so the eval pauses 30 seconds between cases, and nginx limits `/match` to 4 requests a minute per visitor.
- Revisit with each weekly eval, and when a provider changes its free tier.
