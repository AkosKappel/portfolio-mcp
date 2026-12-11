import os
from typing import Annotated

import httpx2
from fastmcp import FastMCP
from pydantic import Field
from starlette.requests import Request
from starlette.responses import PlainTextResponse

from portfolio_mcp.content import SITE, Kind, Page, Portfolio, Section, profile_section

portfolio = Portfolio(httpx2.AsyncClient(base_url=SITE, timeout=10, follow_redirects=True))

mcp = FastMCP(
    "portfolio",
    instructions=(
        "Answers questions about Ákos Kappel, a full-stack software engineer: his experience, "
        "skills, education and projects, read from his portfolio at akoskappel.dev. "
        "Start with get_profile for an overview or search for a specific skill or topic, "
        "then read full pages with get_page. Link the page URLs you used."
    ),
)
READ_ONLY = {"readOnlyHint": True, "idempotentHint": True}


@mcp.tool(annotations=READ_ONLY)
async def get_profile(
    section: Annotated[
        str | None,
        Field(description="Contact, About, Experience, Education, Skills or Projects"),
    ] = None,
) -> str:
    """Ákos Kappel's profile as Markdown: the whole profile, or one section of it."""
    profile = await portfolio.profile()
    return profile_section(profile, section) if section else profile


@mcp.tool(annotations=READ_ONLY)
async def list_pages() -> list[Page]:
    """Projects and work case studies that have a full page, with a one-line summary each."""
    return await portfolio.pages()


@mcp.tool(annotations=READ_ONLY)
async def get_page(kind: Kind, slug: str) -> str:
    """The full Markdown page of a project or work case study: stack, features, technical
    details and links. Slugs come from list_pages."""
    return await portfolio.page(kind, slug)


@mcp.tool(annotations=READ_ONLY)
async def search(
    query: Annotated[str, Field(description="Keywords such as 'Kubernetes' or 'React Native'")],
    limit: Annotated[int, Field(ge=1, le=20)] = 5,
) -> list[Section]:
    """Sections of the profile and all pages that mention the keywords, best match first,
    each with the URL of the page it comes from."""
    return await portfolio.search(query, limit)


@mcp.resource("portfolio://profile", mime_type="text/markdown")
async def profile_resource() -> str:
    """The whole profile: contact, about, experience, education, skills and projects."""
    return await portfolio.profile()


@mcp.resource("portfolio://projects/{slug}", mime_type="text/markdown")
async def project_resource(slug: str) -> str:
    """The full page of one project."""
    return await portfolio.page("project", slug)


@mcp.resource("portfolio://experience/{slug}", mime_type="text/markdown")
async def case_study_resource(slug: str) -> str:
    """The full page of one work case study."""
    return await portfolio.page("case_study", slug)


@mcp.custom_route("/health", methods=["GET"])
async def health(_request: Request) -> PlainTextResponse:
    return PlainTextResponse("ok")


def main() -> None:
    mcp.run(
        transport="http",
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        # No session state to keep, so clients carry on across restarts and deploys.
        stateless_http=True,
        # Guards a server bound to localhost against DNS rebinding. The public server needs
        # no guard: it is read-only and open to everyone anyway.
        host_origin_protection="auto",
        show_banner=False,
    )
