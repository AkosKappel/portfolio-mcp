import httpx2
import pytest
from conftest import SITE_FILES
from fastmcp import Client
from fastmcp.exceptions import ToolError

from portfolio_mcp import content, server
from portfolio_mcp.content import SITE

pytestmark = pytest.mark.anyio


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
            "url": "https://akoskappel.dev/projects/core3",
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
    result = await call("get_page", slug="skysense")
    assert result["result"].startswith("# SkySense")


async def test_get_page_fetches_only_listed_slugs(requests: list[str]) -> None:
    with pytest.raises(ToolError, match="Unknown page '../llms-full.txt'. Known: core3, skysense"):
        await call("get_page", slug="../llms-full.txt")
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


async def test_search_skips_a_missing_page(
    requests: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delitem(SITE_FILES, "/projects/core3.md")
    result = await call("search", query="zod")
    assert [s["title"] for s in result["result"]] == ["Technical details"]


async def test_search_fails_when_a_page_cannot_be_read(
    requests: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(SITE_FILES, "/projects/core3.md", 503)
    with pytest.raises(ToolError):
        await call("search", query="zod")


async def test_search_rejects_a_long_query(requests: list[str]) -> None:
    with pytest.raises(ToolError, match="200 characters"):
        await call("search", query="a " * 101)
    assert requests == []


async def test_old_copy_while_the_site_is_down(
    requests: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    await call("list_pages")
    monkeypatch.setattr(content, "CACHE_SECONDS", 0)
    monkeypatch.setattr(content, "RETRY_SECONDS", 0)
    monkeypatch.delitem(SITE_FILES, "/llms.txt")
    assert len((await call("list_pages"))["result"]) == 2
    assert requests == ["/llms.txt"] * 2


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
