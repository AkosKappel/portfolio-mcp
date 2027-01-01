# Spec

Portfolio MCP lets anyone ask an AI assistant about Ákos Kappel's work, and matches a job description against it. Source: portfolio backlog item S-23 (2026-12-09).

## Goals

1. **MCP server** (FastMCP, Streamable HTTP) that serves the portfolio content as tools and resources: projects, experience and skills. Anyone can add it to Claude or another MCP client.
2. **Job-match agent** (FastAPI) that takes a job description and returns structured output: matched and missing skills, each backed by a link to a portfolio page. It reads full pages through the MCP server's tools.
3. **Production parts:** pytest tests and an eval suite in CI (prompt-injection cases included), Docker, GitHub Actions, OpenTelemetry traces with tokens and cost per request, secrets kept out of the code.

Not in scope: an LLM inside the MCP server, routing the portfolio chat (`portfolio-assistant`) through this server, replacing its recruiter mode.

## Content source

The portfolio site publishes everything the server needs as plain text:

| URL | Contents |
| --- | --- |
| `https://akoskappel.dev/llms.txt` | Index of pages |
| `https://akoskappel.dev/llms-full.txt` | All content in one file |
| `https://akoskappel.dev/projects/<slug>.md` | One project or work case study page, fetched at the URL `llms.txt` links to |

The server reads these over HTTP and keeps no copy in the repository, so the portfolio stays the single source.

## Stack

| Part | Choice |
| --- | --- |
| Language | Python 3.15, uv, ruff, pytest |
| MCP server | FastMCP, Streamable HTTP |
| Agent service | FastAPI, one app with the MCP server ([0001](decisions/0001-one-service-for-mcp-and-agent.md)) |
| LLM layer | Pydantic AI: structured output, MCP client, OpenTelemetry built in |
| LLM provider | Free tiers with fallback: Gemini Flash-Lite, then Groq ([0003](decisions/0003-model-order.md)). No payment method on any account |

## Hosting

On the home server, like the other self-hosted apps: `~/deploy/portfolio-mcp` with Docker Compose, the image from GHCR, nginx in front, a Cloudflare Tunnel and `mcp.akoskappel.dev`. nginx rate-limits each visitor. The agent endpoint also has hourly and daily limits in the app (`limits.py`), per visitor and for everyone, because each request costs free-tier quota. Azure Container Apps with Terraform is an optional later step.

## Milestones

1. MCP server with tools and resources over the portfolio content, tested in memory. Done 2026-12-11.
2. Docker image, CI, deploy on the home server, link from the portfolio's `/assistant` page. 2026-12-11: image, CI and deploy files ready and checked locally; GitHub repo pushed the same day; left: go-live.
3. Job-match agent with structured output and an eval suite in CI. Done 2026-12-11: 9 of 9 eval cases with the default chain ([0003](decisions/0003-model-order.md)).
4. OpenTelemetry traces with tokens and cost per request. Done 2026-12-11 ([0004](decisions/0004-traces-to-logfire-over-otlp.md)); the Logfire token is set at go-live.
5. Portfolio: project page, Python MCP and agents in `skills.ts`, the `/assistant` link. 2026-12-11: ready on the portfolio's local branch `portfolio-mcp`, merged after go-live.
