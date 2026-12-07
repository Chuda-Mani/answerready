"""llms.txt check: does the site have a short summary file for AI tools?

llms.txt is a newer, simple idea (see llmstxt.org): a Markdown file at
https://<site>/llms.txt that tells AI tools what the site is and which pages matter:

    # BrightSmile Dental                      <- title (required)
    > Family dental clinic in Vijayawada.     <- one-line summary
    ## Key pages
    - [Services](https://.../services): treatments and prices

Trap we avoid: many sites answer "200 OK" with their normal HTML "page not found"
page instead of a real file. That is reported as "invalid", not "found".
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx

from app.fetcher import FetchError, Resolver, fetch_url, resolve_host

MARKDOWN_LINK = re.compile(r"\[[^\]]+\]\([^)\s]+\)")  # [text](url)


@dataclass
class LlmsTxtReport:
    url: str
    # "found", "missing", "invalid" (HTML page or empty), "unreachable", or
    # "not_checked" (the site's robots.txt doesn't let bots read it)
    status: str
    has_title: bool = False  # first line is "# Something"
    has_summary: bool = False  # has a "> one-line summary"
    link_count: int = 0  # number of [text](url) links

    @property
    def found(self) -> bool:
        return self.status == "found"


def llms_txt_url_for(site_url: str) -> str:
    parts = urlsplit(site_url)
    return f"{parts.scheme}://{parts.netloc}/llms.txt"


def evaluate_llms_txt(text: str) -> tuple[bool, bool, int]:
    """(has_title, has_summary, link_count) for the text of an llms.txt file."""
    lines = [line.strip() for line in text.lstrip("﻿").splitlines() if line.strip()]
    has_title = bool(lines) and lines[0].startswith("# ")
    has_summary = any(line.startswith("> ") for line in lines)
    return has_title, has_summary, len(MARKDOWN_LINK.findall(text))


async def check_llms_txt(
    site_url: str,
    *,
    client: httpx.AsyncClient | None = None,
    resolver: Resolver = resolve_host,
) -> LlmsTxtReport:
    url = llms_txt_url_for(site_url)
    try:
        result = await fetch_url(url, client=client, resolver=resolver)
    except FetchError:
        return LlmsTxtReport(url, "unreachable")

    if 400 <= result.status_code < 500:
        return LlmsTxtReport(url, "missing")
    if not 200 <= result.status_code < 300:
        return LlmsTxtReport(url, "unreachable")

    text = result.text.strip()
    looks_like_html = "html" in result.content_type.lower() or text.startswith("<")
    if not text or looks_like_html:
        return LlmsTxtReport(url, "invalid")

    has_title, has_summary, links = evaluate_llms_txt(text)
    return LlmsTxtReport(url, "found", has_title, has_summary, links)
