"""Tests for the llms.txt check."""

import httpx
import pytest

from app.checks.llms_txt import check_llms_txt, evaluate_llms_txt, llms_txt_url_for

GOOD_LLMS_TXT = """# BrightSmile Dental

> Family dental clinic in Vijayawada, open Monday to Saturday.

## Key pages
- [Services](https://brightsmile-dental.example/services): treatments and prices
- [Book](https://brightsmile-dental.example/book): online booking
"""


async def fake_resolver(host: str) -> list[str]:
    return ["93.184.216.34"]


async def run_check(handler):
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        return await check_llms_txt(
            "https://brightsmile-dental.example/about", client=client, resolver=fake_resolver
        )


def test_url():
    assert llms_txt_url_for("https://a.example/x?y=1") == "https://a.example/llms.txt"


def test_evaluate_good_file():
    assert evaluate_llms_txt(GOOD_LLMS_TXT) == (True, True, 2)


def test_evaluate_file_without_title_or_summary():
    assert evaluate_llms_txt("Some notes\n- [A](https://a.example)\n") == (False, False, 1)


@pytest.mark.anyio
async def test_found():
    requested = []

    def handler(request):
        # The connection goes to the checked IP; the site's name travels in the Host header.
        requested.append(f"{request.url.scheme}://{request.headers['host']}{request.url.path}")
        return httpx.Response(200, text=GOOD_LLMS_TXT, headers={"content-type": "text/plain"})

    report = await run_check(handler)
    assert requested == ["https://brightsmile-dental.example/llms.txt"]
    assert report.status == "found"
    assert report.found is True
    assert (report.has_title, report.has_summary, report.link_count) == (True, True, 2)


@pytest.mark.anyio
async def test_missing():
    report = await run_check(lambda request: httpx.Response(404))
    assert report.status == "missing"
    assert report.found is False


@pytest.mark.anyio
async def test_html_not_found_page_with_200_is_invalid():
    def handler(request):
        return httpx.Response(200, html="<html><body><h1>Page not found</h1></body></html>")

    assert (await run_check(handler)).status == "invalid"


@pytest.mark.anyio
async def test_html_sent_as_plain_text_is_invalid():
    def handler(request):
        return httpx.Response(
            200, text="<!DOCTYPE html><html></html>", headers={"content-type": "text/plain"}
        )

    assert (await run_check(handler)).status == "invalid"


@pytest.mark.anyio
async def test_empty_file_is_invalid():
    def handler(request):
        return httpx.Response(200, text="  \n ", headers={"content-type": "text/plain"})

    assert (await run_check(handler)).status == "invalid"


@pytest.mark.anyio
async def test_server_error_and_connection_failure_are_unreachable():
    assert (await run_check(lambda request: httpx.Response(500))).status == "unreachable"

    def refuse(request):
        raise httpx.ConnectError("refused", request=request)

    assert (await run_check(refuse)).status == "unreachable"
