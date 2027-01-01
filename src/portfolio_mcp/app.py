"""One service: the MCP server at /mcp and the job-match agent at /match."""

import asyncio
import logging
import os

import httpx2
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
from pydantic_ai.exceptions import AgentRunError, FallbackExceptionGroup

from portfolio_mcp import telemetry
from portfolio_mcp.agent import JobMatch, match_job
from portfolio_mcp.limits import MatchLimiter
from portfolio_mcp.server import mcp

logger = logging.getLogger(__name__)

# Under the 120 s nginx waits, so a stuck run ends with an answer instead of going on unseen.
MATCH_SECONDS = 110
limiter = MatchLimiter()

# No session state to keep, so MCP clients carry on across restarts and deploys.
mcp_app = mcp.http_app(path="/mcp", stateless_http=True)

app = FastAPI(
    title="Portfolio MCP",
    description="MCP server and job-match agent over Ákos Kappel's portfolio.",
    lifespan=mcp_app.lifespan,
)


class MatchRequest(BaseModel):
    job_description: str = Field(min_length=100, max_length=10_000)


@app.post(
    "/match",
    responses={
        429: {"description": "The hourly or daily limit is reached"},
        503: {"description": "The models or the portfolio are unavailable right now"},
    },
)
async def match(body: MatchRequest, request: Request) -> JobMatch:
    """Which requirements of a job the portfolio shows, each with the pages that show it."""
    if reason := limiter.refuse(request.client.host if request.client else "unknown"):
        raise HTTPException(429, reason)
    try:
        async with asyncio.timeout(MATCH_SECONDS):
            result = await match_job(body.job_description)
    except (AgentRunError, FallbackExceptionGroup, httpx2.HTTPError, TimeoutError) as error:
        # Type and status only: provider error bodies can name the account.
        logger.warning(
            "Job match failed: %s %s", type(error).__name__, getattr(error, "status_code", "")
        )
        raise HTTPException(
            503, "The job match is unavailable right now. Try again later."
        ) from error
    usage = result.usage
    logger.info(
        "Job match: model=%s requests=%d tokens=%d/%d cost_usd=%s",
        result.model,
        usage.requests,
        usage.input_tokens,
        usage.output_tokens,
        usage.cost_usd,
    )
    return result


# Last, so the routes above take precedence: /mcp and /health come from the MCP app.
app.mount("/", mcp_app)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s %(message)s")
    telemetry.setup()
    uvicorn.run(
        app,
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        proxy_headers=True,
    )
