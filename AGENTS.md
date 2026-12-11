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
| `uv run pytest` | Tests (in-memory MCP client, no network or model) |
| `uv run ruff check && uv run ruff format --check` | Lint and format check |

## Rules

- **The portfolio is the source.** Content is read from `akoskappel.dev` (`llms.txt`, page Markdown), never copied into this repository.
- **No LLM in the MCP server.** Only the agent service calls a model.
- **Secrets.** API keys live in `.env` (ignored). `.env.example` lists the names only.
