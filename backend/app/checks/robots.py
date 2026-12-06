"""AI crawler check: does the site's robots.txt let AI bots read it?

robots.txt is a small file of "house rules" for bots, at https://<site>/robots.txt:

    User-agent: GPTBot     <- the rules below are for ChatGPT's bot
    Disallow: /            <- don't read anything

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

# The AI bots we check: robots.txt name -> the AI product it feeds.
# Note: Google-Extended controls Gemini. Google's AI Overviews use the normal Googlebot.
AI_CRAWLERS = {
    "GPTBot": "ChatGPT (OpenAI)",
    "PerplexityBot": "Perplexity",
    "ClaudeBot": "Claude (Anthropic)",
    "Google-Extended": "Gemini (Google)",
}


@dataclass
class RobotsGroup:
    """One block of rules and the bots (user agents) it applies to."""

    agents: list[str] = field(default_factory=list)  # lowercased names, "*" = everyone
    rules: list[tuple[bool, str]] = field(default_factory=list)  # (is_allow, path pattern)


@dataclass
class CrawlerAccess:
    bot: str  # e.g. "GPTBot"
    product: str  # e.g. "ChatGPT (OpenAI)"
    allowed: bool


@dataclass
class RobotsReport:
    robots_url: str
    status: str  # "found", "missing" (no file: all allowed) or "unreachable" (server error)
    crawlers: list[CrawlerAccess]

    @property
    def blocked_bots(self) -> list[str]:
        return [c.bot for c in self.crawlers if not c.allowed]

    @property
    def all_allowed(self) -> bool:
        return not self.blocked_bots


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
        CrawlerAccess(bot=bot, product=product, allowed=is_allowed(groups, bot))
        for bot, product in AI_CRAWLERS.items()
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
        return RobotsReport(url, "found", evaluate_robots(result.text))
    if 400 <= result.status_code < 500:  # 404 and friends: no file, everything allowed
        return _all_bots(url, "missing", allowed=True)
    return _all_bots(url, "unreachable", allowed=False)  # 5xx server error


def _all_bots(url: str, status: str, *, allowed: bool) -> RobotsReport:
    crawlers = [CrawlerAccess(bot, product, allowed) for bot, product in AI_CRAWLERS.items()]
    return RobotsReport(url, status, crawlers)
