"""Tests for the AI crawler (robots.txt) check."""

import httpx
import pytest

from app.checks.robots import (
    CRAWLERS,
    check_robots,
    evaluate_robots,
    is_allowed,
    parse_robots,
    robots_url_for,
)

ALL_BOTS = set(CRAWLERS)


def blocked(robots_txt: str) -> set[str]:
    """Names of the AI bots this robots.txt blocks from the homepage."""
    return {c.bot for c in evaluate_robots(robots_txt) if not c.allowed}


# ---------- common real-world robots.txt files ----------


def test_empty_file_allows_everyone():
    assert blocked("") == set()


def test_star_disallow_all_blocks_every_bot():
    assert blocked("User-agent: *\nDisallow: /\n") == ALL_BOTS


def test_only_gptbot_blocked():
    assert blocked("User-agent: GPTBot\nDisallow: /\n") == {"GPTBot"}


def test_several_bots_sharing_one_group():
    txt = "User-agent: GPTBot\nUser-agent: ClaudeBot\nDisallow: /\n"
    assert blocked(txt) == {"GPTBot", "ClaudeBot"}


def test_specific_group_beats_star_group():
    txt = "User-agent: *\nDisallow: /\n\nUser-agent: GPTBot\nAllow: /\n"
    assert blocked(txt) == ALL_BOTS - {"GPTBot"}


def test_star_rules_do_not_apply_to_bot_with_own_group():
    # GPTBot has its own (harmless) group, so the "*" block does not apply to it.
    txt = "User-agent: GPTBot\nDisallow: /admin\n\nUser-agent: *\nDisallow: /\n"
    assert "GPTBot" not in blocked(txt)


def test_names_and_keywords_ignore_upper_and_lower_case():
    assert blocked("user-agent: gptbot\nDISALLOW: /\n") == {"GPTBot"}


def test_comments_blank_lines_and_other_lines_are_ignored():
    txt = (
        "﻿# robots.txt for example.com\n"
        "\n"
        "Sitemap: https://example.com/sitemap.xml\n"
        "User-agent: PerplexityBot  # Perplexity\n"
        "Crawl-delay: 10\n"
        "Disallow: /   # keep out\n"
    )
    assert blocked(txt) == {"PerplexityBot"}


def test_empty_disallow_means_allow_all():
    assert blocked("User-agent: *\nDisallow:\n") == set()


def test_blocking_only_private_folders_keeps_homepage_open():
    assert blocked("User-agent: *\nDisallow: /admin/\nDisallow: /cart\n") == set()


def test_rules_before_any_user_agent_are_ignored():
    assert blocked("Disallow: /\nUser-agent: *\nAllow: /\n") == set()


def test_blocking_training_bots_keeps_search_bots_allowed():
    # A common, valid choice: opt out of AI training but stay in AI search.
    txt = "User-agent: GPTBot\nUser-agent: ClaudeBot\nUser-agent: Google-Extended\nDisallow: /\n"
    results = {c.bot: c for c in evaluate_robots(txt)}
    assert all(not c.allowed for c in results.values() if c.group == "training")
    assert all(c.allowed for c in results.values() if c.group == "search")


def test_every_crawler_has_a_known_group():
    assert {group for _, group in CRAWLERS.values()} == {"search", "training", "user"}
    assert {c.group for c in evaluate_robots("")} == {"search", "training", "user"}


# ---------- the standard's matching rules ----------


def test_longest_rule_wins():
    # "Allow: /$" (only the homepage) is longer than "Disallow: /", so the homepage is open.
    groups = parse_robots("User-agent: *\nDisallow: /\nAllow: /$\n")
    assert is_allowed(groups, "GPTBot", "/") is True
    assert is_allowed(groups, "GPTBot", "/about") is False


def test_allow_wins_a_tie():
    assert blocked("User-agent: *\nDisallow: /\nAllow: /\n") == set()


def test_wildcards():
    groups = parse_robots("User-agent: *\nDisallow: /*.pdf$\nDisallow: /search*\n")
    assert is_allowed(groups, "GPTBot", "/files/menu.pdf") is False
    assert is_allowed(groups, "GPTBot", "/files/menu.pdf?v=2") is True  # "$" = must end there
    assert is_allowed(groups, "GPTBot", "/search?q=teeth") is False
    assert is_allowed(groups, "GPTBot", "/about") is True


def test_disallow_star_blocks_everything():
    assert blocked("User-agent: *\nDisallow: /*\n") == ALL_BOTS


def test_rule_is_a_prefix_match():
    groups = parse_robots("User-agent: *\nDisallow: /admin\n")
    assert is_allowed(groups, "GPTBot", "/admin/users") is False
    assert is_allowed(groups, "GPTBot", "/administrator") is False  # prefix match, as in the RFC
    assert is_allowed(groups, "GPTBot", "/about") is True


# ---------- downloading robots.txt ----------


def test_robots_url_for():
    assert robots_url_for("https://example.com/about?x=1") == "https://example.com/robots.txt"
    assert robots_url_for("http://www.example.com") == "http://www.example.com/robots.txt"


async def fake_resolver(host: str) -> list[str]:
    return ["93.184.216.34"] if host.endswith("example.com") else []


def fake_web(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def run_check(handler, site="https://example.com/about"):
    async with fake_web(handler) as client:
        return await check_robots(site, client=client, resolver=fake_resolver)


@pytest.mark.anyio
async def test_found_robots_file():
    requested = []

    def handler(request):
        # The connection goes to the checked IP; the site's name travels in the Host header.
        requested.append(f"{request.url.scheme}://{request.headers['host']}{request.url.path}")
        return httpx.Response(200, text="User-agent: GPTBot\nDisallow: /\n")

    report = await run_check(handler)

    assert requested == ["https://example.com/robots.txt"]
    assert report.status == "found"
    assert report.blocked_bots == ["GPTBot"]
    assert report.all_allowed is False


@pytest.mark.anyio
async def test_missing_robots_file_allows_everyone():
    report = await run_check(lambda request: httpx.Response(404))
    assert report.status == "missing"
    assert report.all_allowed is True


@pytest.mark.anyio
async def test_server_error_counts_as_blocked():
    report = await run_check(lambda request: httpx.Response(503))
    assert report.status == "unreachable"
    assert set(report.blocked_bots) == ALL_BOTS


@pytest.mark.anyio
async def test_connection_failure_counts_as_unreachable():
    def handler(request):
        raise httpx.ConnectError("refused", request=request)

    report = await run_check(handler)
    assert report.status == "unreachable"
    assert set(report.blocked_bots) == ALL_BOTS
