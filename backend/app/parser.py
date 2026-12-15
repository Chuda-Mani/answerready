"""Page reader: turns raw HTML into the facts our checks need.

Input: the HTML text of one page and its address.
Output: a ParsedPage with the title, headings, visible text, links, etc.

This is plain code with no AI and no network, so the same page always gives the same result.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urldefrag, urljoin, urlsplit

from bs4 import BeautifulSoup

# Tags whose content a visitor never reads as page text.
INVISIBLE_TAGS = ["script", "style", "noscript", "template", "svg", "iframe", "head"]
# Repeated site furniture (menus, footers). Left out so the text is the page's real content.
BOILERPLATE_TAGS = ["nav", "footer"]
# Links to files like these are not web pages, so the crawler should skip them.
NON_PAGE_EXTENSIONS = (
    ".pdf", ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".ico",
    ".zip", ".rar", ".mp3", ".mp4", ".mov", ".avi", ".css", ".js", ".xml",
    ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
)  # fmt: skip
# Tags that hold one "block" of reading text: a heading, a paragraph, a list item...
BLOCK_TAGS = ["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "blockquote", "dt", "dd", "td"]
# Where FAQ questions sit when they are not headings: click-to-open accordions
# (<details><summary>Question?</summary>...) and FAQ lists (<dl><dt>Question?</dt><dd>...).
FAQ_QUESTION_TAGS = ["summary", "dt"]
MAX_QUESTION_WORDS = 30  # longer than this is a paragraph that happens to end in "?"


@dataclass
class Heading:
    level: int  # 1 for <h1>, 2 for <h2>, ...
    text: str


@dataclass
class ParsedPage:
    url: str
    title: str = ""
    meta_description: str = ""
    meta_robots: str = ""  # e.g. "noindex, nofollow"; empty if the page has none
    lang: str = ""  # e.g. "en"
    headings: list[Heading] = field(default_factory=list)
    faq_questions: list[str] = field(default_factory=list)  # accordion / FAQ-list questions
    text: str = ""  # visible main text, whitespace tidied
    blocks: list[str] = field(default_factory=list)  # headings and paragraphs, in reading order
    internal_links: list[str] = field(default_factory=list)
    external_links: list[str] = field(default_factory=list)  # links to other sites (LinkedIn...)
    has_email_link: bool = False  # a mailto: link somewhere on the page
    link_labels: list[str] = field(default_factory=list)  # short link texts, menus included

    @property
    def word_count(self) -> int:
        return len(self.text.split())


def clean_text(value: str | None) -> str:
    """Squash runs of spaces, tabs and newlines into single spaces."""
    return re.sub(r"\s+", " ", value or "").strip()


def parse_html(html: str, url: str) -> ParsedPage:
    """Read one page's HTML. Never raises on messy HTML; missing parts come back empty."""
    soup = BeautifulSoup(html, "html.parser")
    page = ParsedPage(url=url)

    if soup.title:
        page.title = clean_text(soup.title.get_text())
    page.meta_description = _meta_content(soup, "description")
    page.meta_robots = _meta_content(soup, "robots").lower()
    if soup.html and soup.html.get("lang"):
        page.lang = clean_text(str(soup.html["lang"])).lower()

    # Links are read before we remove the menus, because menus hold most of a site's links.
    page.internal_links = _internal_links(soup, url)
    page.external_links = _external_links(soup, url)
    page.has_email_link = any(
        str(a["href"]).strip().lower().startswith("mailto:") for a in soup.find_all("a", href=True)
    )
    page.link_labels = _link_labels(soup)

    for tag in soup(INVISIBLE_TAGS + BOILERPLATE_TAGS):
        tag.decompose()  # delete the tag and everything inside it

    page.headings = [
        Heading(level=int(h.name[1]), text=clean_text(h.get_text(" ")))
        for h in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"])
        if clean_text(h.get_text(" "))
    ]
    page.faq_questions = _faq_questions(soup)
    page.text = clean_text(soup.get_text(" "))
    page.blocks = _text_blocks(soup) or ([page.text] if page.text else [])
    return page


def _text_blocks(soup: BeautifulSoup) -> list[str]:
    """Text of each heading/paragraph, in order. A block that contains other blocks
    (like a <li> holding a <p>) is skipped so no text is counted twice."""
    blocks = []
    for tag in soup.find_all(BLOCK_TAGS):
        if tag.find(BLOCK_TAGS):
            continue
        text = clean_text(tag.get_text(" "))
        if text:
            blocks.append(text)
    return blocks


def _faq_questions(soup: BeautifulSoup) -> list[str]:
    """Visible questions that are not headings: accordion titles and FAQ-list terms."""
    questions = []
    for tag in soup.find_all(FAQ_QUESTION_TAGS):
        text = clean_text(tag.get_text(" "))
        if text.endswith("?") and len(text.split()) <= MAX_QUESTION_WORDS:
            questions.append(text)
    return questions


def _meta_content(soup: BeautifulSoup, name: str) -> str:
    """Content of <meta name="..."> (name matched case-insensitively), or ''."""
    for meta in soup.find_all("meta"):
        if str(meta.get("name", "")).lower() == name:
            return clean_text(str(meta.get("content", "")))
    return ""


def page_key(url: str) -> str:
    """One spelling per page, so "https://site.com" and "https://site.com/" (or
    "https://site.com/#top") count as the same page and are never read twice."""
    parts = urlsplit(urldefrag(url).url)
    path = parts.path or "/"
    query = f"?{parts.query}" if parts.query else ""
    return f"{parts.scheme}://{(parts.hostname or '').lower()}{path}{query}"


def same_site(host_a: str, host_b: str) -> bool:
    """example.com and www.example.com count as the same site."""
    return host_a.removeprefix("www.") == host_b.removeprefix("www.")


def _internal_links(soup: BeautifulSoup, page_url: str) -> list[str]:
    """Unique links to other pages on the same site, in the order they appear."""
    page_host = urlsplit(page_url).hostname or ""
    page_itself = page_key(page_url)
    links: list[str] = []
    seen: set[str] = set()

    for a in soup.find_all("a", href=True):
        href = str(a["href"]).strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        absolute = urldefrag(urljoin(page_url, href)).url  # drop "#section" parts
        parts = urlsplit(absolute)
        if parts.scheme not in ("http", "https"):
            continue
        if not same_site(parts.hostname or "", page_host):
            continue
        if parts.path.lower().endswith(NON_PAGE_EXTENSIONS):
            continue
        key = page_key(absolute)
        if key == page_itself or key in seen:
            continue
        seen.add(key)
        links.append(absolute)
    return links


def _external_links(soup: BeautifulSoup, page_url: str) -> list[str]:
    """Unique http(s) links to other sites, in the order they appear."""
    page_host = urlsplit(page_url).hostname or ""
    links: list[str] = []
    for a in soup.find_all("a", href=True):
        absolute = urldefrag(urljoin(page_url, str(a["href"]).strip())).url
        parts = urlsplit(absolute)
        if parts.scheme in ("http", "https") and parts.hostname:
            if not same_site(parts.hostname, page_host) and absolute not in links:
                links.append(absolute)
    return links


def _link_labels(soup: BeautifulSoup) -> list[str]:
    """Unique short link texts ("About", "Projects", "Contact"), menus included."""
    labels: list[str] = []
    for a in soup.find_all("a"):
        text = clean_text(a.get_text(" "))
        if text and len(text.split()) <= 4 and text.lower() not in (x.lower() for x in labels):
            labels.append(text)
    return labels
