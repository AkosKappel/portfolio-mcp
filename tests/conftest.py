"""A mocked akoskappel.dev, and no real model requests in tests."""

import httpx2
import pytest
from pydantic_ai import models

from portfolio_mcp import server
from portfolio_mcp.content import SITE, Portfolio

models.ALLOW_MODEL_REQUESTS = False

SITE_FILES: dict[str, str | int] = {
    "/llms.txt": """# Ákos Kappel

> Full-Stack Software Engineer.

## Pages

- [Home](https://akoskappel.dev/)

## Work case studies

- [Core3](https://akoskappel.dev/projects/core3.md): Business platform with nine modules.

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
    "/projects/core3.md": "# Core3\n\n- Stack: Kotlin, Spring Boot\n",
}


@pytest.fixture
def requests(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    seen: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request.url.path)
        text = SITE_FILES.get(request.url.path, 404)
        # A number is a status to answer with instead of a file.
        return httpx2.Response(text) if isinstance(text, int) else httpx2.Response(200, text=text)

    client = httpx2.AsyncClient(base_url=SITE, transport=httpx2.MockTransport(handler))
    monkeypatch.setattr(server, "portfolio", Portfolio(client))
    return seen
