"""One service: the MCP server at /mcp and the job-match agent at /match."""

import logging
import os

import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from pydantic_ai.exceptions import AgentRunError, FallbackExceptionGroup

from portfolio_mcp.agent import JobMatch, match_job
from portfolio_mcp.server import mcp

logger = logging.getLogger(__name__)

# No session state to keep, so MCP clients carry on across restarts and deploys.
mcp_app = mcp.http_app(path="/mcp", stateless_http=True)

app = FastAPI(
    title="Portfolio MCP",
    description="MCP server and job-match agent over Ákos Kappel's portfolio.",
    lifespan=mcp_app.lifespan,
)


class MatchRequest(BaseModel):
    job_description: str = Field(min_length=100, max_length=10_000)


@app.post("/match", responses={503: {"description": "No model is available right now"}})
async def match(request: MatchRequest) -> JobMatch:
    """Which requirements of a job the portfolio shows, each with the pages that show it."""
    try:
        return await match_job(request.job_description)
    except (AgentRunError, FallbackExceptionGroup) as error:
        logger.warning("Job match failed: %r", error)
        raise HTTPException(503, "No model is available right now. Try again later.") from error


# Last, so the routes above take precedence: /mcp and /health come from the MCP app.
app.mount("/", mcp_app)


def main() -> None:
    uvicorn.run(
        app,
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        proxy_headers=True,
    )
