"""Tests for the site crawler, using a fake website (httpx.MockTransport)."""

import httpx
import pytest

from app import crawler
from app.checks.robots import RobotsReport, parse_robots
from app.crawler import SiteNotReadable, crawl_site

SITE = "https://shop.example/"
LONG_TEXT = "Acme Shop is a store in Pune. " + "We sell useful things for every home. " * 30

HOMEPAGE = f"""<html><head><title>Acme Shop | Store in Pune</title></head><body>
<p>{LONG_TEXT}</p>
<a href="/a">A</a> <a href="/b">B</a> <a href="/private/x">Private</a>
<a href="/c">C (redirects to A)</a> <a href="/broken">Broken</a>
<a href="https://elsewhere.example/">Another site</a>
</body></html>"""


def page(title: str) -> str:
    return f"<html><head><title>{title}</title></head><body><p>{LONG_TEXT}</p></body></html>"


def default_routes(path: str) -> httpx.Response:
    routes = {
        "/": httpx.Response(200, html=HOMEPAGE),
        "/a": httpx.Response(200, html=page("Page A of Acme Shop")),
        "/b": httpx.Response(200, html=page("Page B of Acme Shop")),
        "/c": httpx.Response(301, headers={"location": "/a"}),
        "/broken": httpx.Response(500),
    }
    return routes.get(path, httpx.Response(404))


def robots(text: str = "User-agent: *\nDisallow: /private\n") -> RobotsReport:
    return RobotsReport(SITE + "robots.txt", "found", [], parse_robots(text))


async def fake_resolver(host: str) -> list[str]:
    return ["93.184.216.34"]


async def crawl(routes=default_routes, robots_report=None, url=SITE):
    requested = []

    def handler(request):
        requested.append(request.url.path)
        return routes(request.url.path)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await crawl_site(
            url, robots_report or robots(), client=client, resolver=fake_resolver
        )
    return result, requested


def titles(result) -> list[str]:
    return [c.page.title for c in result.pages]


# ---------- reading a normal site ----------


@pytest.mark.anyio
async def test_reads_homepage_and_internal_pages():
    result, requested = await crawl()
    assert titles(result) == [
        "Acme Shop | Store in Pune",
        "Page A of Acme Shop",
        "Page B of Acme Shop",
    ]
    assert "/private/x" not in requested  # robots.txt says no: we respect it
    assert result.skipped == 2  # /c (same page as /a) and /broken
    assert result.js_warning is False


@pytest.mark.anyio
async def test_page_limit(monkeypatch):
    monkeypatch.setattr(crawler, "MAX_EXTRA_PAGES", 1)
    result, requested = await crawl()
    assert titles(result) == ["Acme Shop | Store in Pune", "Page A of Acme Shop"]
    assert "/b" not in requested


@pytest.mark.anyio
async def test_page_redirecting_to_another_site_is_skipped():
    def routes(path):
        if path == "/a":
            return httpx.Response(302, headers={"location": "https://elsewhere.example/"})
        return default_routes(path)

    result, _ = await crawl(routes)
    assert "Page A of Acme Shop" not in titles(result)


# ---------- sites we can't or mustn't read ----------


@pytest.mark.anyio
async def test_robots_txt_forbidding_everything_is_respected():
    with pytest.raises(SiteNotReadable) as error:
        await crawl(robots_report=robots("User-agent: *\nDisallow: /\n"))
    assert error.value.reason == "robots_disallow"


@pytest.mark.anyio
@pytest.mark.parametrize("status", [401, 403, 429])
async def test_blocked_status(status):
    with pytest.raises(SiteNotReadable) as error:
        await crawl(lambda path: httpx.Response(status, html="<h1>Forbidden</h1>"))
    assert error.value.reason == "blocked"
    assert "refused our reader" in error.value.message


@pytest.mark.anyio
async def test_bot_check_page_counts_as_blocked():
    challenge = "<html><title>Just a moment...</title><body>Checking your browser</body></html>"
    with pytest.raises(SiteNotReadable) as error:
        await crawl(lambda path: httpx.Response(200, html=challenge))
    assert error.value.reason == "blocked"


@pytest.mark.anyio
async def test_long_page_mentioning_captcha_is_not_blocked():
    html = page("Contact Acme Shop").replace("</p>", " Our form uses a captcha.</p>")
    result, _ = await crawl(
        lambda path: httpx.Response(200, html=html) if path == "/" else httpx.Response(404)
    )
    assert titles(result) == ["Contact Acme Shop"]


@pytest.mark.anyio
async def test_homepage_error_is_unreachable():
    with pytest.raises(SiteNotReadable) as error:
        await crawl(lambda path: httpx.Response(404))
    assert error.value.reason == "unreachable"


@pytest.mark.anyio
async def test_connection_failure_is_unreachable():
    def refuse(path):
        raise httpx.ConnectError("refused")

    with pytest.raises(SiteNotReadable) as error:
        await crawl(refuse)
    assert error.value.reason == "unreachable"


@pytest.mark.anyio
async def test_non_html_homepage_is_unreachable():
    pdf = httpx.Response(200, content=b"%PDF-1.7", headers={"content-type": "application/pdf"})
    with pytest.raises(SiteNotReadable) as error:
        await crawl(lambda path: pdf)
    assert error.value.message == "That address isn't a web page."


# ---------- JavaScript-built sites ----------


@pytest.mark.anyio
async def test_javascript_built_site_is_flagged():
    app_shell = (
        "<html><head><title>Acme App | Online Store</title>"
        '<script src="/a.js"></script><script src="/b.js"></script><script>boot()</script>'
        '</head><body><div id="root"></div></body></html>'
    )
    result, _ = await crawl(
        lambda path: httpx.Response(200, html=app_shell) if path == "/" else httpx.Response(404)
    )
    assert result.js_warning is True


@pytest.mark.anyio
async def test_homepage_is_not_read_twice():
    # "https://shop.example" and "https://shop.example/" (or "/#top") are the same page.
    # Reading it twice used to flag a false "duplicate title" on almost every site.
    home = HOMEPAGE.replace(
        '<a href="/a">', '<a href="/">Home</a> <a href="/#top">Top</a> <a href="/a">'
    )

    def routes(path):
        return httpx.Response(200, html=home) if path == "/" else default_routes(path)

    result, requested = await crawl(routes=routes, url="https://shop.example")
    assert titles(result) == [
        "Acme Shop | Store in Pune",
        "Page A of Acme Shop",
        "Page B of Acme Shop",
    ]
    assert requested.count("/") == 1


@pytest.mark.anyio
async def test_short_site_builder_page_with_captcha_in_its_code_is_not_blocked():
    # Wix pages are short in plain HTML and carry "captcha" inside their scripts.
    wix_like = (
        "<html><head><title>Dr Kalyans Dental Care | dental clinic in Hyderabad</title>"
        '<script>window.recaptchaKey="x"; loadCaptcha(); /cdn-cgi/challenge-platform/x.js</script>'
        "</head><body><h1>Dental care</h1>"
        "<p>A trusted dental clinic in Hyderabad.</p></body></html>"
    )
    result, _ = await crawl(lambda path: httpx.Response(200, html=wix_like))
    assert result.pages[0].page.title.startswith("Dr Kalyans")


@pytest.mark.anyio
async def test_short_page_showing_a_captcha_message_is_blocked():
    shown = (
        "<html><title>Security check</title>"
        "<body><p>Please solve the CAPTCHA to continue.</p></body></html>"
    )
    with pytest.raises(SiteNotReadable) as exc:
        await crawl(lambda path: httpx.Response(200, html=shown))
    assert exc.value.reason == "blocked"
