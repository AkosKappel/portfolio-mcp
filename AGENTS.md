# Portfolio MCP

MCP server and job-match agent over Ákos Kappel's portfolio content. The workspace rules in `~/projects/AGENTS.md` apply; this file adds what is specific to this project.

## Project context

| File | Contents |
| --- | --- |
| [docs/spec.md](docs/spec.md) | Goals, design, hosting, milestones |
| [docs/decisions/](docs/decisions/) | One record per design decision: context, options, decision, consequences |

Keep them current in the same commit as the change.

## Commands

uv only (`uv.lock`).

| Command | What it does |
| --- | --- |
| `uv run portfolio-mcp` | MCP server on `http://127.0.0.1:8000/mcp` (`HOST`, `PORT` override) |
| `deploy/smoke.sh <url>` | Health check plus a `list_pages` call against a running server; CI and `deploy.sh` run it |
| `uv run pytest` | Tests (in-memory MCP client, no network or model) |
| `uv run ruff check && uv run ruff format --check` | Lint and format check |

## Layout

| Path | Contents |
| --- | --- |
| `src/portfolio_mcp/content.py` | Reading, caching, parsing and searching the site's Markdown. Knows the site's layout |
| `src/portfolio_mcp/server.py` | MCP tools and resources, thin wrappers over `content.py` |
| `Dockerfile` | Image published to `ghcr.io/akoskappel/portfolio-mcp` by CI on `main` |
| `deploy/` | Production files for `~/deploy/portfolio-mcp`, see [deploy/README.md](deploy/README.md) |
| `tests/` | Tests against a mocked site (`httpx2.MockTransport`) and the search ranking |

## Rules

- **The portfolio is the source.** Content is read from `akoskappel.dev` (`llms.txt`, page Markdown), never copied into this repository.
- **The site's format is a contract.** Parsing relies on the layout of `llms.txt` (`## Projects`, `## Work case studies`, `- [Title](url.md): summary`) and the `## ` sections of `llms-full.txt`, built by `src/lib/llms.ts` in the portfolio. Change both together.
- **Only listed pages are fetched.** A slug must appear in `llms.txt` before it is requested, so tool input never builds an arbitrary URL.
- **Machine load.** Build the image locally at most once, as a check, and remove it afterwards. CI builds and scans it.
- **No LLM in the MCP server.** Only the agent service calls a model.
- **Secrets.** API keys live in `.env` (ignored). `.env.example` lists the names only.
