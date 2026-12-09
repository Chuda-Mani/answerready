"""Tests for the full audit runner, on a fake website."""

import httpx
import pytest

from app.audit import JS_WARNING, run_audit

DENTAL_HOME = """<html lang="en"><head>
<title>BrightSmile Dental | Dentist in Vijayawada</title>
<script type="application/ld+json">{"@type": "Dentist", "name": "BrightSmile Dental",
 "telephone": "+91 00000 00000", "address": "12 MG Road, Vijayawada",
 "openingHours": "Mo-Sa 09:00-19:00", "url": "https://dental.example/"}</script>
</head><body>
<h1>BrightSmile Dental</h1>
<p>BrightSmile Dental is a family dental clinic in Vijayawada.</p>
<a href="/faq">FAQ</a>
</body></html>"""

FAQ_PAGE = """<html><head><title>Dental FAQs | BrightSmile Dental Vijayawada</title></head><body>
<h2>Do you treat children?</h2><p>Yes, from age 3.</p>
<h2>Do you accept walk-ins?</h2><p>Yes.</p>
</body></html>"""


def dental_site(path: str) -> httpx.Response:
    routes = {
        "/robots.txt": httpx.Response(200, text="User-agent: GPTBot\nDisallow: /\n"),
        "/": httpx.Response(200, html=DENTAL_HOME),
        "/faq": httpx.Response(200, html=FAQ_PAGE),
    }
    return routes.get(path, httpx.Response(404))


async def fake_resolver(host: str) -> list[str]:
    return ["93.184.216.34"]


async def audit(routes):
    steps = []
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: routes(request.url.path))
    ) as client:
        result = await run_audit(
            "dental.example", client=client, resolver=fake_resolver, on_progress=steps.append
        )
    return result, steps


@pytest.mark.anyio
async def test_full_report():
    result, steps = await audit(dental_site)

    assert steps == ["crawlers", "pages", "schema", "score"]
    assert result["status"] == "done"
    assert result["url"] == "https://dental.example"
    assert result["pages_read"] == 2
    assert result["scoring_version"] == "3"
    assert result["site_type"] == "business"  # Dentist schema: a business
    assert sum(i["points"] for i in result["issues"]) == 100 - result["score"]
    assert [c["key"] for c in result["categories"]] == [
        "crawlers",
        "structured_data",
        "answer_first",
        "business",
        "questions",
    ]
    # Facts from the checks are in the report for the website to show.
    assert result["business"]["name"] == "BrightSmile Dental"
    assert result["business"]["missing_fields"] == []
    assert result["answer_first"]["words_before_answer"] == 2
    assert result["question_headings"] == ["Do you treat children?", "Do you accept walk-ins?"]
    assert result["llms_txt"]["status"] == "missing"
    gptbot = next(c for c in result["crawlers"] if c["bot"] == "GPTBot")
    assert (gptbot["group"], gptbot["allowed"]) == ("training", False)
    assert any(i["id"] == "robots_training" for i in result["issues"])
    assert result["warnings"] == []
    assert result["how_we_score"]


@pytest.mark.anyio
async def test_site_that_blocks_us_is_reported_honestly():
    def routes(path):
        return (
            httpx.Response(403, html="<h1>Access Denied</h1>")
            if path == "/"
            else httpx.Response(404)
        )

    result, steps = await audit(routes)
    assert result["status"] == "blocked"
    assert result["reason"] == "blocked"
    assert "refused our reader" in result["message"]
    assert "score" not in result  # no made-up score for a site we couldn't read
    assert steps == ["crawlers", "pages"]


@pytest.mark.anyio
async def test_robots_txt_forbidding_all_bots():
    def routes(path):
        if path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /\n")
        raise AssertionError(f"must not read {path}")

    result, _ = await audit(routes)
    assert (result["status"], result["reason"]) == ("blocked", "robots_disallow")
    assert all(not c["allowed"] for c in result["crawlers"])


@pytest.mark.anyio
async def test_unreachable_site_fails():
    result, _ = await audit(lambda path: httpx.Response(404))
    assert (result["status"], result["reason"]) == ("failed", "unreachable")


@pytest.mark.anyio
async def test_javascript_warning_is_in_the_report():
    shell = (
        "<html><head><title>Acme App | Online Store</title><script></script><script></script>"
        '<script></script></head><body><div id="root"></div></body></html>'
    )

    def routes(path):
        return httpx.Response(200, html=shell) if path == "/" else httpx.Response(404)

    result, _ = await audit(routes)
    assert result["status"] == "done"
    assert result["warnings"] == [JS_WARNING]
