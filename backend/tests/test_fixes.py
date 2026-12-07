"""Tests for the code-written fixes. Each fix is run back through our own checkers to
prove it really solves the issue."""

import json
import re
from pathlib import Path

import httpx
import pytest

from app.audit import run_audit
from app.checks.llms_txt import evaluate_llms_txt
from app.checks.robots import CRAWLERS, CrawlerAccess, RobotsReport, evaluate_robots
from app.checks.schema import BusinessInfo, check_structured_data
from app.fixes import (
    build_code_fixes,
    business_name,
    business_schema_fix,
    llms_fix,
    noindex_fix,
    robots_fix,
)
from app.parser import parse_html

URL = "https://acme.example/"
FIXTURES = Path(__file__).parent / "fixtures"


def page(title="Acme Plumbing | Plumber in Pune", extra_head="", url=URL):
    return parse_html(
        f"<html><head><title>{title}</title>{extra_head}</head><body><p>Hi</p></body></html>", url
    )


def robots_report(blocked=(), status="found") -> RobotsReport:
    crawlers = [
        CrawlerAccess(bot, product, group, bot not in blocked)
        for bot, (product, group) in CRAWLERS.items()
    ]
    return RobotsReport(URL + "robots.txt", status, crawlers)


def schema_data(code: str) -> dict:
    return json.loads(re.search(r"<script[^>]*>(.*)</script>", code, re.DOTALL).group(1))


# ---------- robots.txt ----------


def test_robots_fix_really_unblocks_the_search_bots():
    original = "User-agent: OAI-SearchBot\nDisallow: /\n\nUser-agent: PerplexityBot\nDisallow: /\n"
    fix = robots_fix(robots_report(blocked={"OAI-SearchBot", "PerplexityBot"}), URL)

    assert fix.issue_ids == ["robots"]
    assert "https://acme.example/robots.txt" in fix.where
    # Paste the fix under the old file, as the instructions say, and check again:
    after = {c.bot: c.allowed for c in evaluate_robots(original + "\n" + fix.code)}
    assert after["OAI-SearchBot"] and after["PerplexityBot"]


def test_training_bots_are_only_an_optional_commented_choice():
    fix = robots_fix(robots_report(blocked={"GPTBot", "ClaudeBot"}), URL)
    assert fix.issue_ids == ["robots_training"]
    assert "Optional" in fix.code
    assert all(line.startswith("#") for line in fix.code.strip().splitlines())
    # Pasting it as-is changes nothing until the owner decides:
    after = {
        c.bot: c.allowed for c in evaluate_robots("User-agent: GPTBot\nDisallow: /\n" + fix.code)
    }
    assert after["GPTBot"] is False


def test_no_robots_fix_when_nothing_is_blocked():
    assert robots_fix(robots_report(), URL) is None


def test_robots_fix_for_a_robots_txt_that_gives_errors():
    fix = robots_fix(robots_report(blocked=CRAWLERS, status="unreachable"), URL)
    assert fix.title == "Make your robots.txt load"
    assert all(c.allowed for c in evaluate_robots(fix.code))


# ---------- noindex ----------


def test_noindex_fix_shows_the_exact_tag_to_remove():
    homepage = page(extra_head='<meta name="robots" content="noindex, follow">')
    assert noindex_fix(homepage).code == '<meta name="robots" content="noindex, follow">'


# ---------- business schema ----------


def test_business_schema_from_scratch_uses_placeholders_not_made_up_facts():
    fix = business_schema_fix([page()], None, ["business"])
    data = schema_data(fix.code)

    assert data["@type"] == "LocalBusiness"
    assert data["name"] == "Acme Plumbing"  # from the title
    assert data["url"] == "https://acme.example/"
    assert fix.placeholders == [
        "[your phone number]",
        "[your full address]",
        "[your opening hours, e.g. Mo-Sa 09:00-19:00]",
    ]
    assert "more exact type" in fix.where
    assert check_structured_data(fix.code, URL).has_business  # our own checker can read it


def test_business_schema_keeps_real_details_and_fills_only_gaps():
    known = BusinessInfo("Plumber", name="Acme Plumbing", telephone="+91 00000 33333", url=URL)
    data = schema_data(business_schema_fix([page()], known, ["business"]).code)
    assert data["@type"] == "Plumber"
    assert data["telephone"] == "+91 00000 33333"
    assert data["address"] == "[your full address]"


def test_online_business_schema_has_no_address_or_hours():
    online = BusinessInfo("OnlineStore", name="Acme Shop", url=URL)
    data = schema_data(business_schema_fix([page()], online, ["business"]).code)
    assert "address" not in data and "openingHours" not in data


def test_hours_already_given_in_detail_are_left_alone():
    known = BusinessInfo("Plumber", name="Acme", opening_hours="listed (openingHoursSpecification)")
    data = schema_data(business_schema_fix([page()], known, ["business"]).code)
    assert "openingHours" not in data


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Acme Plumbing | Plumber in Pune", "Acme Plumbing"),
        ("Home", "[your business name]"),
        ("", "[your business name]"),
    ],
)
def test_business_name(title, expected):
    assert business_name([page(title)], None) == expected


# ---------- llms.txt ----------


def test_llms_fix_passes_our_llms_check():
    pages = [page(), page("Prices | Acme Plumbing", url=URL + "prices")]
    fix = llms_fix(pages, None, "Acme Plumbing is a 24-hour plumber in Pune.")

    assert fix.code.startswith("# Acme Plumbing\n\n> Acme Plumbing is a 24-hour plumber in Pune.")
    assert "- [Prices | Acme Plumbing](https://acme.example/prices)" in fix.code
    has_title, has_summary, links = evaluate_llms_txt(fix.code)
    assert has_title and has_summary and links == 2
    assert fix.placeholders == []


def test_llms_fix_without_a_summary_uses_a_placeholder():
    fix = llms_fix([page()], None, "")
    assert fix.placeholders == ["[one sentence: what you do, for whom, and where]"]


# ---------- choosing fixes for a report ----------


def test_fixes_follow_the_issues():
    fixes = build_code_fixes(
        ["robots", "noindex", "business", "llms", "schema_broken", "answer", "titles"],
        [page(extra_head='<meta name="robots" content="noindex">')],
        robots_report(blocked={"Googlebot"}),
        None,
        broken_blocks=2,
    )
    assert [f.id for f in fixes] == [
        "robots",
        "noindex",
        "business_schema",
        "llms",
        "schema_broken",
    ]
    assert all(f.written_by == "code" for f in fixes)
    assert "2 block(s)" in fixes[-1].code


def test_no_issues_means_no_fixes():
    assert build_code_fixes([], [page()], robots_report(), None, broken_blocks=0) == []


@pytest.mark.anyio
async def test_audit_report_includes_fixes():
    html = (FIXTURES / "cafe_no_faq.html").read_text(encoding="utf-8")

    def site(request):
        return httpx.Response(200, html=html) if request.url.path == "/" else httpx.Response(404)

    async def public_ip(host):
        return ["93.184.216.34"]

    async with httpx.AsyncClient(transport=httpx.MockTransport(site)) as client:
        result = await run_audit("sunrise-cafe.example", client=client, resolver=public_ip)

    fix_ids = [f["id"] for f in result["fixes"]]
    assert "noindex" in fix_ids  # the café homepage has a noindex tag
    assert "business_schema" in fix_ids and "llms" in fix_ids
    issue_ids = {i["id"] for i in result["issues"]}
    assert all(set(f["issue_ids"]) <= issue_ids for f in result["fixes"])


# ---------- improvements found on real sites ----------


def test_business_name_drops_welcome_to():
    assert business_name([page("Welcome to Python.org")], None) == "Python.org"
    assert business_name([page("Home - Acme Bakery")], None) == "Acme Bakery"


def test_llms_leaves_out_descriptions_shared_by_many_pages():
    shared = '<meta name="description" content="The official home of Acme">'
    unique = '<meta name="description" content="Prices for every repair">'
    pages = [
        page("Acme", shared),
        page("Jobs | Acme", shared, URL + "jobs"),
        page("Prices | Acme", unique, URL + "prices"),
    ]
    code = llms_fix(pages, None, "Acme is a plumber.").code
    assert "The official home of Acme" not in code
    assert "- [Prices | Acme](https://acme.example/prices): Prices for every repair" in code


def test_online_business_gets_organization_schema():
    fix = business_schema_fix([page()], None, ["business"], local_hint=False)
    data = schema_data(fix.code)
    assert data["@type"] == "Organization"
    assert "address" not in data and "openingHours" not in data
    assert '"Organization"' in fix.where
    assert check_structured_data(fix.code, URL).has_business


def test_unknown_local_or_online_stays_local_business():
    assert (
        schema_data(business_schema_fix([page()], None, ["business"]).code)["@type"]
        == "LocalBusiness"
    )
