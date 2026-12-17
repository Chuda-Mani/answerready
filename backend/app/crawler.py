"""Site crawler: reads the homepage, then up to MAX_EXTRA_PAGES internal pages.

Rules:
- We respect robots.txt for our own bot (ReadMySiteBot). If it forbids the homepage,
  we stop and report that instead of reading the site.
- If the site blocks us (401/403/429, or a "verify you are human" page), we stop and say
  so honestly. We never turn "we couldn't read it" into "your site is missing things".
- Extra pages are read CONCURRENCY at a time, within CRAWL_TIME_LIMIT seconds. Pages that
  fail are skipped; the homepage alone is enough for a report.
- If the homepage has almost no text but lots of scripts, the site is probably built with
  JavaScript, which we don't run. We flag that so the report can say "may be incomplete".
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx

from app.checks.robots import RobotsReport, is_allowed
from app.fetcher import FetchError, FetchResult, Resolver, fetch_url, make_client, resolve_host
from app.parser import ParsedPage, page_key, parse_html, same_site

OUR_BOT = "ReadMySiteBot"
MAX_EXTRA_PAGES = 15
CONCURRENCY = 5
CRAWL_TIME_LIMIT = 45.0  # seconds for all extra pages together

BLOCKED_STATUS = {401, 403, 429}
# Words a visitor SEES on bot-check and firewall pages (title or text). Only trusted on short
# pages, because a normal page can mention "captcha" in a contact form. We never search the
# page's code: site builders like Wix ship "captcha" in their scripts on every page, and
# Cloudflare adds its "challenge-platform" script to ordinary pages too.
CHALLENGE_MARKERS = (
    "just a moment...",
    "attention required",
    "verify you are human",
    "are you a robot",
    "checking your browser",
    "access denied",
    "captcha",
)
SHORT_PAGE_WORDS = 150
JS_PAGE_MAX_WORDS = 80  # homepage with fewer words than this...
JS_PAGE_MIN_SCRIPTS = 3  # ...and at least this many <script> tags looks JavaScript-built


class SiteNotReadable(Exception):
    """We couldn't read the site. `reason` is "blocked", "robots_disallow" or "unreachable"."""

    def __init__(self, reason: str, message: str):
        super().__init__(message)
        self.reason = reason
        self.message = message


@dataclass
class CrawledPage:
    page: ParsedPage
    html: str


@dataclass
class CrawlResult:
    pages: list[CrawledPage]  # homepage first
    skipped: int  # internal pages we tried but couldn't read
    js_warning: bool  # the homepage looks built with JavaScript


def _path_of(url: str) -> str:
    parts = urlsplit(url)
    return (parts.path or "/") + (f"?{parts.query}" if parts.query else "")


def _is_html(result: FetchResult) -> bool:
    content_type = result.content_type.lower()
    if content_type:
        return "html" in content_type
    return result.text.lstrip()[:1] == "<"


def looks_blocked(result: FetchResult, page: ParsedPage) -> bool:
    if result.status_code in BLOCKED_STATUS:
        return True
    if page.word_count >= SHORT_PAGE_WORDS:
        return False
    visible = f"{page.title} {page.text}".lower()  # what a visitor sees, not the code
    return any(marker in visible for marker in CHALLENGE_MARKERS)


def looks_javascript_built(html: str, page: ParsedPage) -> bool:
    lowered = html.lower()
    if "enable javascript" in lowered and page.word_count < SHORT_PAGE_WORDS:
        return True
    return page.word_count < JS_PAGE_MAX_WORDS and lowered.count("<script") >= JS_PAGE_MIN_SCRIPTS


async def crawl_site(
    url: str,
    robots: RobotsReport,
    *,
    client: httpx.AsyncClient | None = None,
    resolver: Resolver = resolve_host,
) -> CrawlResult:
    """Read the homepage and up to MAX_EXTRA_PAGES internal pages. Raises SiteNotReadable."""
    if not is_allowed(robots.groups, OUR_BOT, _path_of(url)):
        raise SiteNotReadable(
            "robots_disallow",
            "This site's robots.txt asks bots not to read it, so we respected that and didn't "
            "read the pages. Blocking bots also keeps AI search tools out.",
        )

    own_client = client is None
    if client is None:
        client = make_client()
    try:
        homepage = await _read_homepage(url, client, resolver)
        links = [
            link
            for link in homepage.page.internal_links
            if is_allowed(robots.groups, OUR_BOT, _path_of(link))
        ][:MAX_EXTRA_PAGES]
        extra = await _read_pages(links, homepage.page.url, client, resolver)
    finally:
        if own_client:
            await client.aclose()

    pages = [homepage]
    seen = {page_key(homepage.page.url)}
    for crawled in extra:
        key = page_key(crawled.page.url) if crawled else ""
        if crawled and key not in seen:  # two links can redirect to one page
            seen.add(key)
            pages.append(crawled)
    return CrawlResult(
        pages=pages,
        skipped=len(links) - (len(pages) - 1),
        js_warning=looks_javascript_built(homepage.html, homepage.page),
    )


async def _read_homepage(url: str, client: httpx.AsyncClient, resolver: Resolver) -> CrawledPage:
    try:
        result = await fetch_url(url, client=client, resolver=resolver)
    except FetchError as exc:
        raise SiteNotReadable("unreachable", str(exc)) from exc

    page = parse_html(result.text, result.url)
    if looks_blocked(result, page):
        raise SiteNotReadable(
            "blocked",
            f"Its server refused our reader (it answered {result.status_code} or showed a "
            "bot-check page), so we couldn't see its pages and can't judge its content. "
            "Some AI crawlers may be turned away the same way.",
        )
    if result.status_code >= 400:
        raise SiteNotReadable(
            "unreachable", f"The homepage answered with an error ({result.status_code})."
        )
    if not _is_html(result):
        raise SiteNotReadable("unreachable", "That address isn't a web page.")
    return CrawledPage(page, result.text)


async def _read_pages(
    links: list[str], home_url: str, client: httpx.AsyncClient, resolver: Resolver
) -> list[CrawledPage | None]:
    """Read pages CONCURRENCY at a time. Keeps whatever finished within CRAWL_TIME_LIMIT."""
    if not links:
        return []
    home_host = urlsplit(home_url).hostname or ""
    limit = asyncio.Semaphore(CONCURRENCY)

    async def read_one(link: str) -> CrawledPage | None:
        async with limit:
            try:
                result = await fetch_url(link, client=client, resolver=resolver)
            except FetchError:
                return None
        if result.status_code != 200 or not _is_html(result):
            return None
        if not same_site(urlsplit(result.url).hostname or "", home_host):
            return None  # redirected to another site
        return CrawledPage(parse_html(result.text, result.url), result.text)

    tasks = [asyncio.create_task(read_one(link)) for link in links]
    done, pending = await asyncio.wait(tasks, timeout=CRAWL_TIME_LIMIT)
    for task in pending:
        task.cancel()
    await asyncio.gather(*pending, return_exceptions=True)  # let cancelled tasks finish cleanly
    return [task.result() if task in done and not task.exception() else None for task in tasks]
