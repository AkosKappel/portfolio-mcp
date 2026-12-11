# 0001: One service for the MCP server and the agent

*Status: Accepted · Date: 2026-12-11*

## Context

The spec names two parts: the MCP server and a FastAPI service whose agent uses it. Both run on the home server, where every container takes RAM from the live apps.

## Options

- **Two containers:** the agent calls the public MCP server over HTTP. Shows a remote MCP client, but doubles the images, health checks and deploy steps, and adds a network hop to every tool call.
- **One FastAPI app:** the MCP app is mounted at `/mcp`, the agent at `/match`, and the agent reaches the same server in-process through Pydantic AI's `MCPToolset(mcp)`.

## Decision

One FastAPI app in one container. The agent still talks MCP, to the same server object that the public endpoint serves, so its tools are exactly the public tools.

## Consequences

- One image, one deploy, about 100 MB of RAM.
- A model outage or a slow agent run cannot stop the MCP endpoint, but both restart together.
- Splitting later is a config change: `MCPToolset` also accepts the server's URL.
