# Portfolio MCP

An MCP server that lets an AI assistant answer questions about [Ákos Kappel](https://akoskappel.dev)'s projects, experience and skills, and an agent that matches a job description against them.

Status: in development. Design and milestones are in [docs/spec.md](docs/spec.md).

## Development

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run portfolio-mcp   # http://127.0.0.1:8000/mcp
uv run pytest
uv run ruff check && uv run ruff format --check
```

## License

[MIT](LICENSE)
