# Portfolio MCP

An MCP server that lets an AI assistant answer questions about [Ákos Kappel](https://akoskappel.dev)'s projects, experience and skills, and an agent that matches a job description against them.

Status: in development. Design and milestones are in [docs/spec.md](docs/spec.md).

## Job match

`POST /match` with `{"job_description": "..."}` returns which requirements of the job the portfolio shows, each with a sentence of evidence and the pages that show it, and which it does not. An agent ([Pydantic AI](https://ai.pydantic.dev)) reads the portfolio through the MCP tools below, on free model tiers with fallback. Every cited URL is checked in code: a claim without a real portfolio page behind it (the home page does not count) is moved to missing. Eval cases, including prompt-injection attempts, run weekly in CI ([evals/](evals/cases.json)).

Every match is traced with OpenTelemetry (exported to Logfire): the model requests with their tokens, the MCP tool calls, and the totals with an estimated cost at list prices. The response carries the same numbers in `usage`. Error messages are left out of the traces, because they can quote the job description.

A visitor can run 5 matches an hour and 20 a day, all visitors together 30 and 100; more get a 429. The day starts at midnight Pacific time, like Gemini's daily quota.

## Tools and resources

| Name | What it returns |
| --- | --- |
| `get_profile(section?)` | The whole profile, or one section: Contact, About, Experience, Education, Skills, Projects |
| `list_pages()` | Projects and work case studies with a one-line summary |
| `get_page(kind, slug)` | The full page of a project or case study: stack, features, technical details |
| `search(query, limit?)` | Profile and page sections that mention the keywords, each with its page URL |
| `portfolio://profile` | The whole profile |
| `portfolio://projects/{slug}`, `portfolio://experience/{slug}` | One full page |

Content is read from the site's Markdown exports ([llms.txt](https://akoskappel.dev/llms.txt)) and cached for an hour, so the portfolio stays the only source.

## Development

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync
cp .env.example .env   # free-tier keys for the job match
uv run --env-file .env portfolio-mcp   # http://127.0.0.1:8000/mcp and /match
uv run --env-file .env evals/run.py
uv run pytest
uv run ruff check && uv run ruff format --check
```

## Deployment

CI lints, tests, builds the image, runs a smoke test in the container, scans it with Trivy and publishes it to GHCR on `main`. It runs on the home server behind nginx and a Cloudflare Tunnel: [deploy/README.md](deploy/README.md).

## License

[MIT](LICENSE)
