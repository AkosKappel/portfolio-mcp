import httpx2
import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from portfolio_mcp import server
from portfolio_mcp.content import SITE, Portfolio

pytestmark = pytest.mark.anyio

SITE_FILES = {
    "/llms.txt": """# Ákos Kappel

> Full-Stack Software Engineer.

## Pages

- [Home](https://akoskappel.dev/)

## Work case studies

- [Core3](https://akoskappel.dev/experience/core3.md): Business platform with nine modules.

## Projects

- [SkySense](https://akoskappel.dev/projects/skysense.md): A weather app that answers questions.
""",
    "/llms-full.txt": """# Ákos Kappel

> Full-Stack Software Engineer.

## Contact

- GitHub: https://github.com/AkosKappel

## Skills

### Backend

Comfortable: Python, FastAPI

## Projects

### SkySense (2026, personal)

Weather app built with SvelteKit.
""",
    "/projects/skysense.md": """# SkySense

- Stack: SvelteKit, TypeScript

## Technical details

- Server routes validate answers with Zod
""",
    "/experience/core3.md": "# Core3\n\n- Stack: Kotlin, Spring Boot\n",
}


@pytest.fixture
def requests(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    seen: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request.url.path)
        text = SITE_FILES.get(request.url.path)
        return httpx2.Response(200, text=text) if text else httpx2.Response(404)

    client = httpx2.AsyncClient(base_url=SITE, transport=httpx2.MockTransport(handler))
    monkeypatch.setattr(server, "portfolio", Portfolio(client))
    return seen


async def call(tool: str, **arguments: object) -> object:
    async with Client(server.mcp) as client:
        return (await client.call_tool(tool, arguments)).structured_content


async def test_list_pages(requests: list[str]) -> None:
    result = await call("list_pages")
    assert result["result"] == [
        {
            "kind": "case_study",
            "slug": "core3",
            "title": "Core3",
            "summary": "Business platform with nine modules.",
            "url": "https://akoskappel.dev/experience/core3",
        },
        {
            "kind": "project",
            "slug": "skysense",
            "title": "SkySense",
            "summary": "A weather app that answers questions.",
            "url": "https://akoskappel.dev/projects/skysense",
        },
    ]


async def test_get_page(requests: list[str]) -> None:
    result = await call("get_page", kind="project", slug="skysense")
    assert result["result"].startswith("# SkySense")


async def test_get_page_fetches_only_listed_slugs(requests: list[str]) -> None:
    with pytest.raises(ToolError, match="Unknown project '../llms-full.txt'. Known: skysense"):
        await call("get_page", kind="project", slug="../llms-full.txt")
    assert requests == ["/llms.txt"]


async def test_get_profile_section(requests: list[str]) -> None:
    result = await call("get_profile", section="skills")
    assert result["result"] == "## Skills\n\n### Backend\n\nComfortable: Python, FastAPI"


async def test_get_profile_unknown_section(requests: list[str]) -> None:
    with pytest.raises(ToolError, match="Available: Contact, Skills, Projects"):
        await call("get_profile", section="Hobbies")


async def test_search_profile_and_pages(requests: list[str]) -> None:
    result = await call("search", query="FastAPI")
    assert [(s["title"], s["url"]) for s in result["result"]] == [
        ("Backend", "https://akoskappel.dev/skills")
    ]
    result = await call("search", query="sveltekit")
    assert [(s["title"], s["url"]) for s in result["result"]] == [
        ("SkySense (2026, personal)", "https://akoskappel.dev/projects/skysense"),
        ("SkySense", "https://akoskappel.dev/projects/skysense"),
    ]
    result = await call("search", query="zod typescript")
    assert [s["url"] for s in result["result"]] == ["https://akoskappel.dev/projects/skysense"] * 2


async def test_files_are_cached(requests: list[str]) -> None:
    await call("get_profile")
    await call("get_profile")
    assert requests == ["/llms-full.txt"]


async def test_resources(requests: list[str]) -> None:
    async with Client(server.mcp) as client:
        page = await client.read_resource("portfolio://experience/core3")
        profile = await client.read_resource("portfolio://profile")
    assert page[0].text.startswith("# Core3")
    assert profile[0].text.startswith("# Ákos Kappel")


async def test_health() -> None:
    app = server.mcp.http_app()
    async with httpx2.AsyncClient(transport=httpx2.ASGITransport(app), base_url=SITE) as client:
        response = await client.get("/health")
    assert response.text == "ok"
