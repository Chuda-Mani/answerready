"""Tests for the page title check."""

import pytest

from app.checks.titles import check_titles, title_problems
from app.parser import ParsedPage


@pytest.mark.parametrize(
    ("title", "problems"),
    [
        ("BrightSmile Dental Clinic | Dentist in Vijayawada", []),
        ("Teeth Cleaning Prices in Vijayawada", []),
        ("", ["missing"]),
        ("Home", ["generic"]),
        ("  Contact Us! ", ["generic"]),
        ("ABOUT US", ["generic"]),
        ("BrightSmile Dental", ["too_short"]),
        ("Affordable Family Dental Care, Braces, Implants and Teeth Whitening in Vijayawada",
         ["too_long"]),
    ],
)  # fmt: skip
def test_title_problems(title, problems):
    assert title_problems(title.strip()) == problems


def test_duplicate_titles_across_pages():
    pages = [
        ParsedPage(url="https://a.example/", title="Acme Plumbing | Plumber in Pune"),
        ParsedPage(url="https://a.example/services", title="Acme Plumbing | Plumber in Pune"),
        ParsedPage(url="https://a.example/contact", title="Contact"),
        ParsedPage(url="https://a.example/prices", title="Plumbing Prices in Pune"),
    ]
    report = check_titles(pages)

    assert [p.problems for p in report.pages] == [
        ["duplicate"],
        ["duplicate"],
        ["generic"],
        [],
    ]
    assert report.good_count == 1
    assert report.share_good == 0.25


def test_no_pages():
    report = check_titles([])
    assert report.pages == []
    assert report.share_good == 0.0


def test_too_long_title_gets_half_credit():
    pages = [
        ParsedPage(url="https://a.example/", title="Acme Plumbing | Plumber in Pune"),
        ParsedPage(url="https://a.example/x", title="Acme Plumbing " + "really " * 10 + "long"),
        ParsedPage(url="https://a.example/y", title="Home"),
    ]
    report = check_titles(pages)
    assert [p.credit for p in report.pages] == [1.0, 0.5, 0.0]
    assert report.credit == 1.5
