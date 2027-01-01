"""Portfolio content, read from the plain-text exports of akoskappel.dev."""

import asyncio
import logging
import re
import time
from dataclasses import dataclass, replace
from typing import Literal
from urllib.parse import urlsplit

import httpx2

logger = logging.getLogger(__name__)

SITE = "https://akoskappel.dev"
CACHE_SECONDS = 3600
RETRY_SECONDS = 60

Kind = Literal["project", "case_study"]
# For each page kind: its heading in llms.txt.
KINDS: dict[str, str] = {"project": "Projects", "case_study": "Work case studies"}
PAGE_LINK = re.compile(
    r"^- \[(?P<title>[^\]]+)\]\((?P<url>\S+)/(?P<slug>[\w-]+)\.md\): (?P<summary>.+)$"
)
TERM = re.compile(r"[\w+#.]+")


@dataclass(frozen=True)
class Page:
    kind: Kind
    slug: str
    title: str
    summary: str
    url: str


@dataclass(frozen=True)
class Section:
    title: str
    url: str
    text: str


def parse_pages(llms_txt: str) -> list[Page]:
    """Projects and work case studies listed in llms.txt."""
    headings = {heading: kind for kind, heading in KINDS.items()}
    pages = []
    for block in re.split(r"\n(?=## )", llms_txt):
        heading, _, body = block.partition("\n")
        kind = headings.get(heading.removeprefix("## "))
        if kind is None:
            continue
        for line in body.splitlines():
            if match := PAGE_LINK.match(line):
                url = f"{match['url']}/{match['slug']}"
                pages.append(Page(kind, match["slug"], match["title"], match["summary"], url))
    return pages


def profile_section(profile: str, name: str) -> str:
    """One `## ` section of llms-full.txt, matched case-insensitively."""
    blocks = re.split(r"\n(?=## )", profile)
    for block in blocks[1:]:
        if block.partition("\n")[0].removeprefix("## ").lower() == name.lower():
            return block.strip()
    available = ", ".join(block.partition("\n")[0].removeprefix("## ") for block in blocks[1:])
    raise ValueError(f"Unknown section {name!r}. Available: {available}")


def split_sections(markdown: str, url: str | None = None) -> list[Section]:
    """Split Markdown at its #, ## and ### headings.

    Without a url, each section links to the site page named after its `## ` heading,
    which is how llms-full.txt is laid out (## Skills -> /skills).
    """
    sections = []
    # The introduction above the first ## is on the About page too. The home page is no evidence:
    # with its URL accepted, a made-up skill could pass for a proven one.
    h2 = "About"
    for block in re.split(r"\n(?=#{1,3} )", markdown.strip()):
        heading = block.partition("\n")[0]
        title = heading.lstrip("#").strip()
        if heading.startswith("## "):
            h2 = title
        sections.append(Section(title, url or f"{SITE}/{h2.lower()}", block.strip()))
    return sections


def search_sections(sections: list[Section], query: str, limit: int) -> list[Section]:
    """Sections that contain the most query terms as whole words, best first."""
    # Only the end is trimmed: without its dot, ".NET" would match "U-Net" and "net worth".
    terms = {term.rstrip(".") for term in TERM.findall(query.lower())} - {""}
    # The term comes first and the check before it last, so the scan can jump between occurrences
    # of the term. A leading lookbehind would run at every character, many times slower.
    # A term that starts with a symbol (escaped, so with a backslash) may follow a letter: ASP.NET.
    patterns = [
        re.compile(rf"{term}(?!\w)" + (rf"(?<!\w{term})" if term[0] != "\\" else ""))
        for term in map(re.escape, terms)
    ]
    scored = []
    for section in sections:
        text = section.text.lower()
        counts = [len(pattern.findall(text)) for pattern in patterns]
        matched = sum(1 for count in counts if count)
        if matched:
            scored.append((matched, sum(counts), section))
    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [section for _, _, section in scored[:limit]]


class Portfolio:
    """Reads the site's Markdown and keeps each file for CACHE_SECONDS, longer while the site
    cannot be reached."""

    def __init__(self, client: httpx2.AsyncClient) -> None:
        self._client = client
        self._cache: dict[str, tuple[float, str]] = {}

    async def _fetch(self, path: str) -> str:
        cached = self._cache.get(path)
        if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
            return cached[1]
        try:
            response = await self._client.get(path)
            response.raise_for_status()
        except httpx2.HTTPError:
            if cached is None:
                raise
            # Serve the old copy and ask the site again in RETRY_SECONDS.
            self._cache[path] = (time.monotonic() - CACHE_SECONDS + RETRY_SECONDS, cached[1])
            return cached[1]
        self._cache[path] = (time.monotonic(), response.text)
        return response.text

    async def profile(self) -> str:
        return await self._fetch("/llms-full.txt")

    async def pages(self) -> list[Page]:
        return parse_pages(await self._fetch("/llms.txt"))

    async def page(self, slug: str, kind: Kind | None = None) -> str:
        # Only slugs listed in llms.txt are fetched, so callers cannot reach other paths.
        pages = [page for page in await self.pages() if kind in (None, page.kind)]
        match = next((page for page in pages if page.slug == slug), None)
        if match is None:
            known = ", ".join(sorted(page.slug for page in pages))
            raise ValueError(f"Unknown page {slug!r}. Known: {known}")
        # The path llms.txt links to, since a page's kind does not fix where it lives.
        return await self._fetch(f"{urlsplit(match.url).path}.md")

    async def _page_or_nothing(self, page: Page) -> str:
        """A page's text, or nothing when llms.txt lists a page the site no longer has. Other
        errors still fail the search: a result without an unreachable page would be misleading."""
        try:
            return await self.page(page.slug, page.kind)
        except httpx2.HTTPStatusError as error:
            if error.response.status_code != 404:
                raise
            logger.warning("Listed page is missing: %s", page.url)
            return ""

    async def urls(self) -> set[str]:
        """Every page URL the tools link to: the full pages and the profile's section pages."""
        sections = split_sections(await self.profile())
        return {page.url for page in await self.pages()} | {section.url for section in sections}

    async def search(self, query: str, limit: int) -> list[Section]:
        pages = await self.pages()
        profile, *texts = await asyncio.gather(
            self.profile(), *(self._page_or_nothing(page) for page in pages)
        )
        # Profile entries such as "### SkySense (2026, personal)" link to their own page.
        urls = {page.title: page.url for page in pages}
        sections = [
            replace(section, url=urls.get(section.title.split(" (")[0], section.url))
            for section in split_sections(profile)
        ]
        for page, text in zip(pages, texts, strict=True):
            sections += split_sections(text, page.url)
        return search_sections(sections, query, limit)
