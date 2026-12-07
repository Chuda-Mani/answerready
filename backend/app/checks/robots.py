"""AI crawler check: does the site's robots.txt let AI bots read it?

robots.txt is a small file of "house rules" for bots, at https://<site>/robots.txt:

    User-agent: GPTBot     <- the rules below are for OpenAI's training bot
    Disallow: /            <- don't read anything

Bots come in three groups (from each company's own documentation, checked 2026-12):
- search:   find and index pages so AI answers can quote and link them. These matter most.
- training: collect pages to train future AI models. Blocking them is a valid choice and
            does NOT remove a site from AI search (OpenAI says so explicitly).
- user:     visit a page when a person asks the AI about it. They may ignore robots.txt,
            so we show them but don't score them.

We follow the official standard (RFC 9309):
- A group made for one specific bot beats the "*" (everyone) group.
- If several rules match a path, the longest one wins; on a tie, Allow wins.
- "*" in a rule means "anything", "$" at the end means "the path ends here".
- No robots.txt (404 etc.) means everything is allowed.
- A server error means bots may treat the whole site as blocked.

We check the homepage ("/"): if a bot can't read that, it can't read the site.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import httpx

from app.fetcher import FetchError, Resolver, fetch_url, resolve_host

# The bots we check: robots.txt name -> (what it does, group).
# Sources: developers.openai.com/api/docs/bots, support.claude.com (article 8896518),
# docs.perplexity.ai (Perplexity crawlers), developers.google.com/crawling (Google-Extended).
CRAWLERS: dict[str, tuple[str, str]] = {
    # search: these decide whether AI answers can find and quote the site
    "OAI-SearchBot": ("ChatGPT search", "search"),
    "Claude-SearchBot": ("Claude search", "search"),
    "PerplexityBot": ("Perplexity search", "search"),
    "Googlebot": ("Google Search and AI Overviews", "search"),
    "Bingbot": ("Bing and Microsoft Copilot", "search"),
    # training: future AI models learning from the site
    "GPTBot": ("OpenAI model training", "training"),
    "ClaudeBot": ("Anthropic model training", "training"),
    "Google-Extended": ("Gemini training and grounding", "training"),
    # user: fetches when a person asks the AI about a page (may ignore robots.txt)
    "ChatGPT-User": ("ChatGPT visits for a user", "user"),
    "Claude-User": ("Claude visits for a user", "user"),
    "Perplexity-User": ("Perplexity visits for a user", "user"),
}


@dataclass
class RobotsGroup:
    """One block of rules and the bots (user agents) it applies to."""

    agents: list[str] = field(default_factory=list)  # lowercased names, "*" = everyone
    rules: list[tuple[bool, str]] = field(default_factory=list)  # (is_allow, path pattern)


@dataclass
class CrawlerAccess:
    bot: str  # e.g. "OAI-SearchBot"
    product: str  # e.g. "ChatGPT search"
    group: str  # "search", "training" or "user"
    allowed: bool


@dataclass
class RobotsReport:
    robots_url: str
    status: str  # "found", "missing" (no file: all allowed) or "unreachable" (server error)
    crawlers: list[CrawlerAccess]
    groups: list[RobotsGroup] = field(default_factory=list)  # parsed rules, for our own crawler

    @property
    def blocked_bots(self) -> list[str]:
        return [c.bot for c in self.crawlers if not c.allowed]

    @property
    def all_allowed(self) -> bool:
        return not self.blocked_bots

    def in_group(self, group: str) -> list[CrawlerAccess]:
        return [c for c in self.crawlers if c.group == group]


def parse_robots(text: str) -> list[RobotsGroup]:
    """Split robots.txt into groups. Unknown lines (Sitemap, Crawl-delay, ...) are ignored."""
    groups: list[RobotsGroup] = []
    current: RobotsGroup | None = None
    last_line_was_agent = False

    for raw_line in text.lstrip("﻿").splitlines():
        line = raw_line.split("#", 1)[0].strip()  # drop comments
        if ":" not in line:
            continue
        key, value = (part.strip() for part in line.split(":", 1))
        key = key.lower()

        if key == "user-agent":
            # Several User-agent lines in a row share one group.
            if current is None or not last_line_was_agent:
                current = RobotsGroup()
                groups.append(current)
            current.agents.append(value.lower())
            last_line_was_agent = True
        elif key in ("allow", "disallow"):
            last_line_was_agent = False
            if current is None:  # rule before any User-agent: not valid, skip it
                continue
            if key == "disallow" and value == "":  # "Disallow:" with nothing = allow all
                continue
            current.rules.append((key == "allow", value))
    return groups


def _pattern_matches(pattern: str, path: str) -> bool:
    """Does a rule like '/private*' or '/$' match this path?"""
    regex = re.escape(pattern).replace(r"\*", ".*")
    if regex.endswith(r"\$"):
        regex = regex[:-2] + "$"
    return re.match(regex, path) is not None


def is_allowed(groups: list[RobotsGroup], bot: str, path: str = "/") -> bool:
    """May this bot read this path?"""
    bot = bot.lower()
    chosen = [g for g in groups if bot in g.agents]
    if not chosen:  # no group for this bot by name: use the "*" group(s)
        chosen = [g for g in groups if "*" in g.agents]

    matches = [
        (len(pattern), is_allow)
        for group in chosen
        for is_allow, pattern in group.rules
        if _pattern_matches(pattern, path)
    ]
    if not matches:
        return True
    _, is_allow = max(matches)  # longest pattern wins; on a tie True (Allow) beats False
    return is_allow


def evaluate_robots(text: str) -> list[CrawlerAccess]:
    """Allowed / blocked for each AI bot, from robots.txt text."""
    groups = parse_robots(text)
    return [
        CrawlerAccess(bot, product, group, allowed=is_allowed(groups, bot))
        for bot, (product, group) in CRAWLERS.items()
    ]


def robots_url_for(site_url: str) -> str:
    """https://example.com/any/page?x=1 -> https://example.com/robots.txt"""
    parts = urlsplit(site_url)
    return f"{parts.scheme}://{parts.netloc}/robots.txt"


async def check_robots(
    site_url: str,
    *,
    client: httpx.AsyncClient | None = None,
    resolver: Resolver = resolve_host,
) -> RobotsReport:
    """Download the site's robots.txt and report which AI bots may read the site."""
    url = robots_url_for(site_url)
    try:
        result = await fetch_url(url, client=client, resolver=resolver)
    except FetchError:
        return _all_bots(url, "unreachable", allowed=False)

    if 200 <= result.status_code < 300:
        return RobotsReport(url, "found", evaluate_robots(result.text), parse_robots(result.text))
    if 400 <= result.status_code < 500:  # 404 and friends: no file, everything allowed
        return _all_bots(url, "missing", allowed=True)
    return _all_bots(url, "unreachable", allowed=False)  # 5xx server error


def _all_bots(url: str, status: str, *, allowed: bool) -> RobotsReport:
    crawlers = [
        CrawlerAccess(bot, product, group, allowed) for bot, (product, group) in CRAWLERS.items()
    ]
    return RobotsReport(url, status, crawlers)
