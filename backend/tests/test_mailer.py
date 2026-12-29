"""Tests for the fixes email (content and the Resend call), the PDF report and private links."""

import asyncio
import json

import httpx
import pytest

from app.fixlinks import SIGNATURE_LENGTH, fixes_url, is_valid, pdf_url, sign
from app.mailer import RESEND_URL, Mailer, MailError, build_fixes_email
from app.report_pdf import build_report_pdf

RESULT = {
    "url": "https://www.dental.example",
    "final_url": "https://www.dental.example/",
    "score": 52,
    "categories": [{"key": "crawlers", "label": "Crawler access", "points": 20, "max_points": 20}],
    "issues": [
        {
            "id": "faq",
            "severity": "critical",
            "title": "No FAQ",
            "detail": "Add one.",
            "points": 10,
        },
        {"id": "llms", "severity": "medium", "title": "No llms.txt", "detail": "", "points": 5},
        {
            "id": "biz",
            "severity": "high",
            "title": "Details unclear <b>",
            "detail": "₹ prices",
            "points": 15,
        },
    ],
    "fixes": [
        {
            "id": "a",
            "issue_ids": ["llms"],
            "title": "Add llms.txt",
            "where": "Root",
            "code": "# Site",
        },
        {
            "id": "b",
            "issue_ids": ["biz"],
            "title": "Add <business> details",
            "where": "<head>",
            "code": "{}",
        },
        {
            "id": "c",
            "issue_ids": ["faq"],
            "title": "Add FAQ schema",
            "where": "<head>",
            "code": "x",
        },
        {"id": "d", "issue_ids": [], "title": "Better titles", "where": "Each page", "code": "t"},
    ],
}
LINK = "https://www.readmysite.in/fixes/abc?t=123"
PDF = "https://www.readmysite.in/fixes/abc/report.pdf?t=123"
RECHECK = "https://www.readmysite.in/#check"


# ---------- the email ----------


def test_the_email_has_the_score_top_fixes_and_both_links():
    email = build_fixes_email(RESULT, fixes_link=LINK, pdf_link=PDF, recheck_link=RECHECK)
    assert email.subject == "Your ReadMySite fixes for dental.example (52/100)"
    for body in (email.text, email.html):
        assert LINK in body and PDF in body and RECHECK in body
        assert "Founder, ReadMySite" in body or "Founder, Read<span" in body  # the signature
        assert "stop" in body  # how to unsubscribe
    # top 3 by points, biggest first, then "and 1 more"
    text = email.text
    assert (
        text.index("Add <business> details")
        < text.index("Add FAQ schema")
        < text.index("Add llms.txt")
    )
    assert "Better titles" not in text and "1 more" in text


def test_the_html_email_escapes_text_from_the_report():
    email = build_fixes_email(RESULT, fixes_link=LINK, pdf_link=PDF, recheck_link=RECHECK)
    assert "Add &lt;business&gt; details" in email.html
    assert "<business>" not in email.html


# ---------- sending through Resend ----------


def run(coro):
    return asyncio.run(coro)


def test_send_posts_to_resend_with_the_key_and_no_attachment():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"id": "email-1"})

    mailer = Mailer(
        "re_test_key", "ReadMySite <hello@readmysite.in>", transport=httpx.MockTransport(handler)
    )
    email = build_fixes_email(RESULT, fixes_link=LINK, pdf_link=PDF, recheck_link=RECHECK)
    run(mailer.send(to="owner@clinic.in", email=email))

    [request] = seen
    assert str(request.url) == RESEND_URL
    assert request.headers["authorization"] == "Bearer re_test_key"
    body = json.loads(request.content)
    assert body["to"] == ["owner@clinic.in"] and body["from"] == "ReadMySite <hello@readmysite.in>"
    assert body["subject"] == email.subject and body["text"] == email.text
    assert "attachments" not in body  # a PDF from a new sender makes Gmail show a warning
    assert "List-Unsubscribe" in body["headers"]


def test_a_refused_send_raises_without_the_address_or_key():
    def handler(request):
        return httpx.Response(
            403,
            json={"name": "validation_error", "message": "You can only send to owner@clinic.in"},
        )

    mailer = Mailer("re_test_key", "x <a@b.in>", transport=httpx.MockTransport(handler))
    email = build_fixes_email(RESULT, fixes_link=LINK, pdf_link=PDF, recheck_link=RECHECK)
    with pytest.raises(MailError) as caught:
        run(mailer.send(to="owner@clinic.in", email=email))
    message = str(caught.value)
    assert "403" in message and "validation_error" in message
    assert "owner@clinic.in" not in message and "re_test_key" not in message


def test_a_network_problem_raises_mail_error():
    def handler(request):
        raise httpx.ConnectError("no route")

    mailer = Mailer("k", "x <a@b.in>", transport=httpx.MockTransport(handler))
    email = build_fixes_email(RESULT, fixes_link=LINK, pdf_link=PDF, recheck_link=RECHECK)
    with pytest.raises(MailError):
        run(mailer.send(to="a@b.in", email=email))


def test_the_mailer_never_shows_its_key():
    assert "re_test_key" not in repr(Mailer("re_test_key", "x <a@b.in>"))


# ---------- the PDF ----------


def test_the_pdf_is_a_real_pdf_and_handles_any_characters():
    pdf = build_report_pdf(
        {**RESULT, "fixes": [{**RESULT["fixes"][0], "code": "₹ 999 · “quotes” — दंत"}]},
        created_at="2026-12-30T10:00:00+00:00",
    )
    assert pdf.startswith(b"%PDF") and len(pdf) > 2000


def test_the_pdf_works_without_fixes_or_issues():
    pdf = build_report_pdf({"url": "https://a.in", "score": 100}, created_at=None)
    assert pdf.startswith(b"%PDF")


# ---------- private links ----------


def test_signatures_are_stable_per_report_and_secret():
    secret = "s" * 40
    assert sign(secret, "abc") == sign(secret, "abc")
    assert sign(secret, "abc") != sign(secret, "abd")
    assert sign(secret, "abc") != sign("t" * 40, "abc")
    assert len(sign(secret, "abc")) == SIGNATURE_LENGTH


def test_only_the_right_signature_is_valid():
    secret = "s" * 40
    assert is_valid(secret, "abc", sign(secret, "abc"))
    assert not is_valid(secret, "abc", sign(secret, "xyz"))
    assert not is_valid(secret, "abc", "")
    assert not is_valid("", "abc", sign("", "abc"))  # no secret: the feature is off


def test_the_link_points_at_the_private_page():
    secret = "s" * 40
    assert fixes_url("https://www.readmysite.in", secret, "abc") == (
        f"https://www.readmysite.in/fixes/abc?t={sign(secret, 'abc')}"
    )


def test_the_pdf_link_also_stays_on_our_site():
    secret = "s" * 40
    assert pdf_url("https://www.readmysite.in", secret, "abc") == (
        f"https://www.readmysite.in/fixes/abc/report.pdf?t={sign(secret, 'abc')}"
    )


def test_the_pdf_is_plain_no_links_scripts_or_attachments():
    pdf = build_report_pdf(RESULT, created_at=None)
    for risky in (b"/URI", b"/JavaScript", b"/JS", b"/Launch", b"/EmbeddedFile", b"/AA"):
        assert risky not in pdf, risky
