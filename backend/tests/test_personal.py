"""Tests for personal sites and portfolios (scoring rules v3): site type, profile, score, fixes."""

import json
from pathlib import Path

import pytest

from app.checks.answer_first import check_answer_first, name_keys
from app.checks.llms_txt import LlmsTxtReport
from app.checks.profile import BUSINESS, PERSONAL, check_profile, detect_site_type
from app.checks.robots import CRAWLERS, CrawlerAccess, RobotsReport
from app.checks.schema import PersonInfo, StructuredDataReport, check_structured_data
from app.fixes import build_code_fixes, person_schema_fix
from app.parser import parse_html
from app.scoring import compute_score

FIXTURES = Path(__file__).parent / "fixtures"
URL = "https://priya.example/"
PORTFOLIO = (FIXTURES / "portfolio.html").read_text(encoding="utf-8")
PERSON_JSONLD = """<script type="application/ld+json">
{"@context": "https://schema.org", "@type": "Person", "name": "Priya Sharma",
 "jobTitle": "UX Designer", "image": {"@type": "ImageObject", "url": "https://priya.example/me.jpg"},
 "sameAs": ["https://www.linkedin.com/in/priya-sharma-example", "https://github.com/priya-example"]}
</script>"""


def robots() -> RobotsReport:
    crawlers = [CrawlerAccess(b, p, g, True) for b, (p, g) in CRAWLERS.items()]
    return RobotsReport(URL + "robots.txt", "found", crawlers)


def llms(found=True) -> LlmsTxtReport:
    return LlmsTxtReport(URL + "llms.txt", "found" if found else "missing", found, found, 3)


def portfolio(extra_head: str = ""):
    html = PORTFOLIO.replace("</head>", extra_head + "\n</head>")
    return [parse_html(html, URL)], [check_structured_data(html, URL)]


def page(body: str, title: str = "Home"):
    return parse_html(f"<html><head><title>{title}</title></head><body>{body}</body></html>", URL)


# ---------- site type ----------


def test_a_portfolio_is_detected_as_personal_and_says_why():
    pages, schemas = portfolio()
    kind = detect_site_type(pages, schemas)
    assert kind.kind == PERSONAL
    assert "first person" in kind.reasons[0]
    assert "Portfolio" in kind.reasons[0] or "Designer" in kind.reasons[0]
    assert "LinkedIn" in kind.reasons[0]


def test_person_schema_alone_means_personal():
    pages, schemas = [page("<p>Welcome.</p>")], [check_structured_data(PERSON_JSONLD, URL)]
    assert detect_site_type(pages, schemas).kind == PERSONAL


def test_business_schema_always_means_business():
    shop = '<script type="application/ld+json">{"@type": "Bakery", "name": "Sunrise"}</script>'
    pages, schemas = portfolio(shop)  # even with a first-person intro and LinkedIn links
    assert detect_site_type(pages, schemas).kind == BUSINESS


def test_one_personal_hint_is_not_enough():
    # A company blog post written in first person, with no other personal signs.
    pages = [page("<p>I am proud to announce our new bakery menu for the season.</p>", "Sunrise")]
    assert detect_site_type(pages, [StructuredDataReport()]).kind == BUSINESS


def test_company_linkedin_pages_dont_count_as_personal():
    body = (
        "<p>I'm happy to welcome you to Sunrise Bakery.</p>"
        '<a href="https://www.linkedin.com/company/sunrise">LinkedIn</a>'
    )
    assert (
        detect_site_type([page(body, "Sunrise Bakery")], [StructuredDataReport()]).kind == BUSINESS
    )


def test_an_author_inside_an_article_is_not_the_page_subject():
    article = (
        '<script type="application/ld+json">{"@type": "Article", "headline": "Bread",'
        ' "author": {"@type": "Person", "name": "Ravi"}}</script>'
    )
    assert check_structured_data(article, URL).person is None


def test_profile_page_and_image_object_are_read():
    profile_page = (
        '<script type="application/ld+json">{"@type": "ProfilePage", "mainEntity":'
        ' {"@type": "Person", "name": "Priya Sharma", "image": {"url": "https://p.example/me.jpg"}}}'
        "</script>"
    )
    person = check_structured_data(profile_page, URL).person
    assert (person.name, person.image) == ("Priya Sharma", "https://p.example/me.jpg")


# ---------- profile details ----------


def test_profile_check_finds_links_contact_and_sections():
    profile = check_profile(portfolio()[0])
    assert profile.profile_links == ["LinkedIn", "GitHub"]
    assert profile.has_contact is True
    assert profile.sections_found == ["about", "work", "experience", "contact"]
    assert profile.sections_missing == ["skills"]


def test_sections_can_come_from_page_addresses():
    home = parse_html('<html><body><a href="/skills">Tools I use</a></body></html>', URL)
    assert "skills" in check_profile([home]).sections_found


# ---------- answer-first ----------


def test_first_person_intro_counts_on_personal_sites_only():
    pages, _ = portfolio()
    names = name_keys(pages[0])
    personal = check_answer_first(pages[0], names, first_person=True)
    # The 4-word heading "Hi, I'm Priya Sharma" is too short to be an answer on its own;
    # the next sentence is, after 4 words: well inside the 60 that earn full points.
    assert personal.words_before_answer == 4
    assert personal.answer_sentence.startswith("Hi, I'm Priya Sharma, a UX designer")
    business = check_answer_first(page("<p>I am delighted to welcome you here today.</p>"), [])
    assert business.words_before_answer is None


# ---------- the score ----------


def test_a_complete_portfolio_scores_100():
    pages, schemas = portfolio(PERSON_JSONLD)
    html = pages[0]
    html.link_labels.append("Skills")
    report = compute_score(pages, schemas, robots(), llms(), site_type=PERSONAL)
    assert report.score == 100, [(i.id, i.points) for i in report.issues]
    labels = {c.key: c.label for c in report.categories}
    assert labels["business"] == "Profile details"
    assert labels["questions"] == "Sections and titles"


def test_the_sample_portfolio_without_schema():
    pages, schemas = portfolio()
    report = compute_score(pages, schemas, robots(), llms(found=False), site_type=PERSONAL)
    assert [(i.id, i.points) for i in report.issues] == [
        ("person_schema", 25),  # no structured data at all: one cause, one issue
        ("llms", 5),
        ("sections", 2),  # Skills missing
    ]
    assert report.score == 68
    assert sum(i.points for i in report.issues) == 100 - report.score


def test_the_same_portfolio_judged_as_a_business_scores_lower():
    pages, schemas = portfolio()
    business = compute_score(pages, schemas, robots(), llms(found=False), site_type=BUSINESS)
    personal = compute_score(pages, schemas, robots(), llms(found=False), site_type=PERSONAL)
    assert business.score < personal.score
    assert any(i.id == "business" for i in business.issues)
    assert not any(i.id in ("business", "faq", "questions") for i in personal.issues)


def test_a_bare_personal_page_lists_every_personal_issue():
    pages = [page("<p>Coming soon.</p>")]
    report = compute_score(
        pages, [StructuredDataReport()], robots(), llms(False), site_type=PERSONAL
    )
    ids = {i.id for i in report.issues}
    assert {"person_schema", "profile_links", "contact", "sections", "answer", "llms"} <= ids
    assert sum(i.points for i in report.issues) == 100 - report.score


def test_incomplete_person_schema_is_one_medium_issue():
    partial = (
        '<script type="application/ld+json">{"@type": "Person", "name": "Priya Sharma"}</script>'
    )
    pages, schemas = portfolio(partial)
    report = compute_score(pages, schemas, robots(), llms(), site_type=PERSONAL)
    details = next(i for i in report.issues if i.id == "person_details")
    assert (details.severity, details.points) == ("medium", 5)
    assert "role" in details.detail and "photo" in details.detail


@pytest.mark.parametrize(
    "extra", ["", PERSON_JSONLD, '<script type="application/ld+json">{bad</script>']
)
def test_personal_points_always_add_up(extra):
    pages, schemas = portfolio(extra)
    report = compute_score(pages, schemas, robots(), llms(False), site_type=PERSONAL)
    assert sum(i.points for i in report.issues) == 100 - report.score


# ---------- fixes ----------


def test_person_fix_uses_the_sites_own_facts_and_passes_our_check():
    pages, _ = portfolio()
    profile = check_profile(pages)
    fix = person_schema_fix(pages, None, profile, ["person_schema"])
    data = json.loads(fix.code.split("\n", 1)[1].rsplit("\n", 1)[0])
    assert data["@type"] == "Person"
    assert data["name"] == "Priya Sharma"  # from the page title
    assert data["sameAs"] == [
        "https://www.linkedin.com/in/priya-sharma-example",
        "https://github.com/priya-example",
    ]  # the links actually on the page, not invented ones
    assert "[your role, e.g. Python developer]" in fix.placeholders
    assert check_structured_data(fix.code, URL).person.name == "Priya Sharma"


def test_personal_fixes_cover_every_personal_issue_without_doubling_contact():
    pages = [page("<p>Coming soon.</p>")]
    profile = check_profile(pages)
    issue_ids = ["person_schema", "profile_links", "contact", "sections", "llms"]
    fixes = build_code_fixes(issue_ids, pages, robots(), None, 0, profile=profile)
    ids = [f.id for f in fixes]
    assert ids == ["person_schema", "profile_links", "contact", "sections", "llms"]
    sections = next(f for f in fixes if f.id == "sections")
    assert 'id="contact"' not in sections.code  # the contact fix already adds one
    llms_fix = next(f for f in fixes if f.id == "llms")
    assert "[your business name]" not in llms_fix.code


def test_fix_placeholders_dont_invent_a_persons_details():
    fix = person_schema_fix([page("<p>Hi.</p>", "Home")], PersonInfo(), None, ["person_details"])
    assert '"name": "[your name]"' in fix.code
    assert "[link to a photo of you]" in fix.placeholders
