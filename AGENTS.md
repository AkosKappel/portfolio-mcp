# Portfolio MCP

MCP server and job-match agent over Ákos Kappel's portfolio content, served by one FastAPI app. The workspace rules in `~/projects/AGENTS.md` apply; this file adds what is specific to this project.

## Project context

| File | Contents |
| --- | --- |
| [docs/spec.md](docs/spec.md) | Goals, design, hosting, milestones |
| [docs/decisions/](docs/decisions/) | One record per design decision: context, options, decision, consequences |

Keep them current in the same commit as the change.

## Commands

uv only (`uv.lock`). Commands that call a model need `--env-file .env` (copy `.env.example`).

| Command | What it does |
| --- | --- |
| `uv run --env-file .env portfolio-mcp` | The app on `http://127.0.0.1:8000`: MCP at `/mcp`, job match at `POST /match`, API docs at `/docs` (`HOST`, `PORT` override) |
| `uv run --env-file .env evals/run.py [--model ...] [--case ...]` | Job-match eval against real models and the live site; prints a Markdown report. Spends free-tier quota |
| `deploy/smoke.sh <url>` | Health check plus a `list_pages` call against a running server; CI and `deploy.sh` run it |
| `uv run pytest` | Tests (mocked site, `FunctionModel` instead of a real model, no network) |
| `uv run ruff check && uv run ruff format --check` | Lint and format check |

## Layout

| Path | Contents |
| --- | --- |
| `src/portfolio_mcp/content.py` | Reading, caching, parsing and searching the site's Markdown. Knows the site's layout |
| `src/portfolio_mcp/server.py` | MCP tools and resources, thin wrappers over `content.py` |
| `src/portfolio_mcp/agent.py` | Job-match agent: prompt, output model, model chain, citation filter |
| `src/portfolio_mcp/telemetry.py` | OpenTelemetry setup: OTLP export when `OTEL_EXPORTER_OTLP_ENDPOINT` is set ([0004](docs/decisions/0004-traces-to-logfire-over-otlp.md)) |
| `src/portfolio_mcp/limits.py` | Hourly and daily limits on job matches, per visitor and for everyone |
| `src/portfolio_mcp/app.py` | FastAPI app: `/match`, with the MCP app mounted for `/mcp` and `/health` |
| `evals/` | Eval cases (`cases.json`), runner, and dated reports of local runs in `results/`; CI runs it weekly ([0002](docs/decisions/0002-evals-weekly-in-ci.md)) |
| `Dockerfile` | Image published to `ghcr.io/akoskappel/portfolio-mcp` by CI on `main` |
| `deploy/` | Production files for `~/deploy/portfolio-mcp`, see [deploy/README.md](deploy/README.md) |
| `tests/` | Tests against a mocked site (`httpx2.MockTransport`) and the search ranking |

## Rules

- **The portfolio is the source.** Content is read from `akoskappel.dev` (`llms.txt`, page Markdown), never copied into this repository.
- **The site's format is a contract.** Parsing relies on the layout of `llms.txt` (`## Projects`, `## Work case studies`, `- [Title](url.md): summary`) and the `## ` sections of `llms-full.txt`, built by `src/lib/llms.ts` in the portfolio. Change both together.
- **Only listed pages are fetched.** A slug must appear in `llms.txt` before it is requested, so tool input never builds an arbitrary URL.
- **Machine load.** Build the image locally at most once, as a check, and remove it afterwards. CI builds and scans it.
- **No LLM in the MCP server.** Only the agent calls a model, and only through the MCP tools.
- **Evaluation decides.** A prompt or model change is kept when the eval supports it. Run it before merging such a change, save the report as `evals/results/<date>-<model>.md` and commit it with the change.
- **Citations are checked in code.** A matched skill keeps only URLs of real portfolio pages; with none left it moves to missing. Never relax this to make an eval pass.
- **No visitor text in traces.** Spans carry numbers (tokens, cost, counts), never the job description: keep `include_content=False`, and export through `WithoutErrorText`, since error messages can quote it.
- **Secrets.** Model API keys and the Logfire API key live in `.env` (ignored). `.env.example` lists the names only.
