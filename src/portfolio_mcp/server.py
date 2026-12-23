from typing import Annotated

import httpx2
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from pydantic import Field
from starlette.requests import Request
from starlette.responses import PlainTextResponse

from portfolio_mcp.content import SITE, Page, Portfolio, Section, profile_section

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
# Closed world: the tools read one fixed site, never an address the caller picks.
READ_ONLY = {
    "readOnlyHint": True,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": False,
}


@mcp.tool(annotations=READ_ONLY)
async def get_profile(
    section: Annotated[
        str | None,
        Field(description="Contact, About, Experience, Education, Skills or Projects"),
    ] = None,
) -> str:
    """Ákos Kappel's profile as Markdown: the whole profile, or one section of it."""
    profile = await portfolio.profile()
    if not section:
        return profile
    try:
        return profile_section(profile, section)
    except ValueError as error:
        raise ToolError(str(error)) from error


@mcp.tool(annotations=READ_ONLY)
async def list_pages() -> list[Page]:
    """Projects and work case studies that have a full page, with a one-line summary each."""
    return await portfolio.pages()


@mcp.tool(annotations=READ_ONLY)
async def get_page(slug: str) -> str:
    """The full Markdown page of a project or work case study: stack, features, technical
    details and links. Slugs come from list_pages."""
    try:
        return await portfolio.page(slug)
    except ValueError as error:
        # A wrong slug is the caller's mistake: answer with the known slugs, log no traceback.
        raise ToolError(str(error)) from error


@mcp.tool(annotations=READ_ONLY)
async def search(
    # Every term is counted in every section, so an unlimited query could block the server.
    query: Annotated[
        str, Field(max_length=200, description="Keywords such as 'Kubernetes' or 'React Native'")
    ],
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
    return await portfolio.page(slug, "project")


@mcp.resource("portfolio://experience/{slug}", mime_type="text/markdown")
async def case_study_resource(slug: str) -> str:
    """The full page of one work case study."""
    return await portfolio.page(slug, "case_study")


@mcp.custom_route("/health", methods=["GET"])
async def health(_request: Request) -> PlainTextResponse:
    return PlainTextResponse("ok")
