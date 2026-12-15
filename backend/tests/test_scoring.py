"""Tests for the score calculator and issues list."""

from pathlib import Path

import pytest

from app.checks.llms_txt import LlmsTxtReport
from app.checks.robots import CRAWLERS, CrawlerAccess, RobotsReport
from app.checks.schema import BusinessInfo, FaqItem, StructuredDataReport, check_structured_data
from app.parser import parse_html
from app.scoring import HOW_WE_SCORE, SCORING_VERSION, compute_score

FIXTURES = Path(__file__).parent / "fixtures"
URL = "https://site.example/"

# ---------- builders for test inputs ----------


def robots(blocked=(), status="found") -> RobotsReport:
    crawlers = [
        CrawlerAccess(bot, product, group, bot not in blocked)
        for bot, (product, group) in CRAWLERS.items()
    ]
    return RobotsReport(URL + "robots.txt", status, crawlers)


def llms(status="found", title=True, summary=True) -> LlmsTxtReport:
    return LlmsTxtReport(URL + "llms.txt", status, title, summary, 3)


FULL_BUSINESS = BusinessInfo(
    "Plumber", "Acme Plumbing", "4 MG Road, Pune", "+91 00000 33333", "Mo-Su 00:00-23:59", URL
)
THREE_FAQS = [FaqItem(f"Question {n}?", f"Answer {n}.") for n in range(3)]

PERFECT_HTML = """<html><head><title>Acme Plumbing | 24-hour Plumber in Pune</title></head><body>
<h1>Acme Plumbing</h1>
<p>Acme Plumbing is a 24-hour plumber in Pune.</p>
<h2>Do you work at night?</h2><p>Yes.</p>
<h2>How much is a call-out?</h2><p>From ₹500.</p>
<h2>Do you fix water heaters?</h2><p>Yes.</p>
<h2>Which areas do you cover?</h2><p>All of Pune.</p>
<h2>Can I book online?</h2><p>Yes.</p>
</body></html>"""


def perfect_inputs():
    page = parse_html(PERFECT_HTML, URL)
    schema = StructuredDataReport(faq=THREE_FAQS, business=FULL_BUSINESS)
    return [page], [schema], robots(), llms()


def worst_inputs():
    page = parse_html(
        '<html><head><title>Home</title><meta name="robots" content="noindex"></head>'
        "<body>Coming soon.</body></html>",
        URL,
    )
    return (
        [page],
        [StructuredDataReport(broken_json_ld_blocks=1)],
        robots(CRAWLERS),
        llms("missing"),
    )


def fixture_inputs(name):
    html = (FIXTURES / name).read_text(encoding="utf-8")
    return [parse_html(html, URL)], [check_structured_data(html, URL)], robots(), llms("missing")


def score(inputs):
    return compute_score(*inputs)


def issue(report, issue_id):
    return next(i for i in report.issues if i.id == issue_id)


# ---------- whole-site scenarios ----------


def test_perfect_site_scores_100_with_no_issues():
    report = score(perfect_inputs())
    assert report.score == 100
    assert report.issues == []
    assert all(c.percent == 100 for c in report.categories)
    assert report.grade == "AI can quote you"


def test_worst_site_scores_0_and_lists_critical_issues_first():
    report = score(worst_inputs())
    assert report.score == 0
    assert [(i.id, i.severity, i.points) for i in report.issues] == [
        ("robots", "critical", 13),  # search bots blocked
        ("noindex", "critical", 5),  # homepage asks not to be listed
        ("answer", "high", 20),
        ("business", "high", 15),
        ("faq", "high", 10),  # useful, not required: high, no longer critical (v3)
        ("schema_broken", "high", 10),
        ("questions", "medium", 10),
        ("titles", "medium", 10),
        ("llms", "medium", 5),
        ("robots_training", "medium", 2),  # training bots blocked: only medium
    ]
    assert report.grade == "AI tools struggle to quote you"


def test_dental_clinic_sample():
    report = score(fixture_inputs("dental_clinic.html"))
    assert {c.key: c.points for c in report.categories} == {
        "crawlers": 20,
        "structured_data": 10,  # no FAQ schema, no llms.txt, readable schema (10)
        "answer_first": 20,  # answer after 5 words
        "business": 15,  # Dentist schema with every detail
        "questions": 14,  # 2 question headings (4) + a good title (10)
    }
    assert report.score == 79
    assert [(i.id, i.points) for i in report.issues] == [("faq", 10), ("questions", 6), ("llms", 5)]
    assert report.page_questions == ["Do you accept walk-ins?", "Do you treat children?"]


@pytest.mark.parametrize(
    "inputs",
    [
        perfect_inputs(),
        worst_inputs(),
        fixture_inputs("dental_clinic.html"),
        fixture_inputs("cafe_no_faq.html"),
        fixture_inputs("faq_and_org.html"),
        fixture_inputs("microdata_business.html"),
        fixture_inputs("minimal.html"),
    ],
)
def test_issue_points_always_add_up_to_the_missing_points(inputs):
    report = score(inputs)
    assert sum(i.points for i in report.issues) == 100 - report.score
    assert all(i.points > 0 for i in report.issues)
    assert 0 <= report.score <= 100


# ---------- one area at a time (everything else perfect) ----------


def with_changes(**changes):
    pages, schemas, robots_report, llms_report = perfect_inputs()
    inputs = {"pages": pages, "schemas": schemas, "robots": robots_report, "llms": llms_report}
    inputs.update(changes)
    return compute_score(**inputs)


def test_two_blocked_search_bots_are_critical():
    report = with_changes(robots=robots(blocked={"OAI-SearchBot", "PerplexityBot"}))
    assert report.score == 96
    robots_issue = issue(report, "robots")
    assert (robots_issue.severity, robots_issue.points) == ("critical", 4)
    assert "OAI-SearchBot and PerplexityBot" in robots_issue.detail
    assert "ChatGPT search and Perplexity search" in robots_issue.detail


def test_blocking_googlebot_costs_the_most():
    report = with_changes(robots=robots(blocked={"Googlebot"}))
    assert issue(report, "robots").points == 5


def test_blocking_only_training_bots_is_a_small_medium_issue():
    report = with_changes(robots=robots(blocked={"GPTBot", "ClaudeBot", "Google-Extended"}))
    assert report.score == 98
    assert [(i.id, i.severity) for i in report.issues] == [("robots_training", "medium")]
    assert "does not remove you from AI search" in report.issues[0].detail


def test_some_training_bots_blocked():
    report = with_changes(robots=robots(blocked={"GPTBot"}))
    assert issue(report, "robots_training").points == 1


@pytest.mark.parametrize("meta", ["noindex", "NOINDEX, follow", "none", "noindex,nofollow"])
def test_noindex_homepage_is_critical(meta):
    html = PERFECT_HTML.replace("</title>", f'</title><meta name="robots" content="{meta}">')
    report = with_changes(pages=[parse_html(html, URL)])
    assert report.score == 95
    assert [(i.id, i.severity, i.points) for i in report.issues] == [("noindex", "critical", 5)]


def test_index_follow_is_fine():
    html = PERFECT_HTML.replace("</title>", '</title><meta name="robots" content="index, follow">')
    assert with_changes(pages=[parse_html(html, URL)]).score == 100


def test_user_bots_are_shown_but_not_scored():
    report = with_changes(robots=robots(blocked={"ChatGPT-User", "Claude-User", "Perplexity-User"}))
    assert report.score == 100


def test_unreachable_robots_txt_is_one_issue():
    report = with_changes(robots=robots(blocked=CRAWLERS, status="unreachable"))
    robots_issues = [i for i in report.issues if i.id.startswith("robots")]
    assert [(i.title, i.points) for i in robots_issues] == [
        ("Your robots.txt could not be loaded", 15)
    ]


def test_few_faqs():
    report = with_changes(
        schemas=[StructuredDataReport(faq=THREE_FAQS[:2], business=FULL_BUSINESS)]
    )
    assert report.score == 96
    assert (issue(report, "faq").severity, issue(report, "faq").points) == ("medium", 4)


def test_incomplete_llms_txt():
    report = with_changes(llms=llms(summary=False))
    assert issue(report, "llms").points == 2
    assert "a summary line" in issue(report, "llms").detail


@pytest.mark.parametrize(
    ("story_words", "expected_points"), [(0, 20), (60, 20), (61, 12), (120, 12), (200, 6), (201, 0)]
)
def test_answer_first_points_by_words_before_the_answer(story_words, expected_points):
    story = " ".join(["word"] * story_words)
    html = PERFECT_HTML.replace("<h1>Acme Plumbing</h1>", f"<p>{story}</p>" if story else "")
    report = with_changes(pages=[parse_html(html, URL)])
    answer = next(c for c in report.categories if c.key == "answer_first")
    assert answer.points == expected_points


def test_incomplete_business_details():
    partial = BusinessInfo("Plumber", name="Acme Plumbing", telephone="123", url=URL)
    report = with_changes(schemas=[StructuredDataReport(faq=THREE_FAQS, business=partial)])
    business_issue = issue(report, "business")
    assert (business_issue.severity, business_issue.points) == ("medium", 4)
    assert (
        business_issue.detail
        == "Your business schema doesn't include your address and opening hours."
    )


def test_online_business_is_not_asked_for_address_or_hours():
    online = BusinessInfo("OnlineStore", name="Acme Shop", telephone="123", url=URL)
    report = with_changes(schemas=[StructuredDataReport(faq=THREE_FAQS, business=online)])
    assert report.score == 100


def test_online_business_with_no_way_to_contact():
    online = BusinessInfo("Organization", name="Acme Software", url=URL)
    report = with_changes(schemas=[StructuredDataReport(faq=THREE_FAQS, business=online)])
    business_issue = issue(report, "business")
    assert business_issue.points == 3
    assert business_issue.detail == (
        "Your business schema doesn't include your contact details (phone or email)."
    )


@pytest.mark.parametrize(
    "contact",
    [{"telephone": "123"}, {"email": "hi@acme.example"}, {"contact_point": True}],
)
def test_online_business_may_give_phone_email_or_contact_point(contact):
    # v3.3: many online businesses have no phone line; any way to reach them counts.
    online = BusinessInfo("Organization", name="Acme Software", url=URL, **contact)
    report = with_changes(schemas=[StructuredDataReport(faq=THREE_FAQS, business=online)])
    assert report.score == 100


def test_local_business_still_needs_a_phone():
    local = BusinessInfo(
        "Plumber", "Acme Plumbing", "4 MG Road", "", "Mo-Su", URL, email="hi@acme.example"
    )
    report = with_changes(schemas=[StructuredDataReport(faq=THREE_FAQS, business=local)])
    assert issue(report, "business").detail == (
        "Your business schema doesn't include your phone number."
    )


def test_no_schema_at_all_earns_no_schema_points():
    report = with_changes(schemas=[StructuredDataReport()])
    assert (issue(report, "schema_none").severity, issue(report, "schema_none").points) == (
        "medium",
        10,
    )


def test_business_found_on_another_page_counts():
    pages, _, robots_report, llms_report = perfect_inputs()
    schemas = [StructuredDataReport(faq=THREE_FAQS), StructuredDataReport(business=FULL_BUSINESS)]
    report = compute_score(pages * 2, schemas, robots_report, llms_report)
    assert not any(i.id == "business" for i in report.issues)


def test_grades():
    report = score(perfect_inputs())
    for value, grade in [
        (70, "AI can quote you"),
        (45, "AI quotes you sometimes"),
        (44, "AI tools struggle to quote you"),
    ]:
        report.score = value
        assert report.grade == grade


def test_report_carries_scoring_version_and_how_we_score_text():
    report = score(perfect_inputs())
    assert report.version == SCORING_VERSION == "3.3"
    assert "not a ranking" in HOW_WE_SCORE["business"][0]
    assert "Profile details" in " ".join(HOW_WE_SCORE["personal"])


# ---------- question coverage: FAQs that are not headings (v3.1) ----------

ACCORDION_FAQ = """<html><head><title>Acme Plumbing | 24-hour Plumber in Pune</title></head><body>
<h1>Acme Plumbing</h1><p>Acme Plumbing is a 24-hour plumber in Pune.</p>
<h2>Frequently asked questions</h2>
<details><summary>Do you work at night?</summary><p>Yes.</p></details>
<details><summary>How much is a call-out?</summary><p>From ₹500.</p></details>
<details><summary>Do you fix water heaters?</summary><p>Yes.</p></details>
<dl><dt>Which areas do you cover?</dt><dd>All of Pune.</dd>
<dt>Can I book online?</dt><dd>Yes.</dd></dl>
</body></html>"""


def test_accordion_and_faq_list_questions_count():
    """Real sites often put FAQs in click-to-open accordions, not headings (the bug that
    scored answerready.co's 21-question FAQ as about 1 question)."""
    page = parse_html(ACCORDION_FAQ, URL)
    report = compute_score(
        [page], [StructuredDataReport(faq=THREE_FAQS, business=FULL_BUSINESS)], robots(), llms()
    )
    assert len(report.page_questions) == 5
    assert not any(i.id == "questions" for i in report.issues)


def test_faq_schema_questions_count_only_when_shown_on_the_page():
    page = parse_html(
        "<html><head><title>Acme Plumbing | Plumber in Pune</title></head><body>"
        "<p>Acme Plumbing is a plumber in Pune.</p>"
        "<div class='faq'><b>Do you work at night?</b> Yes, every night.</div></body></html>",
        URL,
    )
    schema = StructuredDataReport(
        faq=[
            FaqItem("Do you work at night?", "Yes."),  # also on the page: counts
            FaqItem("Is this question only in code?", "Yes."),  # hidden: doesn't count
        ]
    )
    report = compute_score([page], [schema], robots(), llms())
    assert report.page_questions == ["Do you work at night?"]


def test_same_question_in_heading_and_schema_counts_once():
    page = parse_html("<html><body><h2>Do you work at night?</h2><p>Yes.</p></body></html>", URL)
    schema = StructuredDataReport(faq=[FaqItem("do you  work at night?", "Yes.")])
    report = compute_score([page], [schema], robots(), llms())
    assert report.page_questions == ["Do you work at night?"]


# ---------- answer in the meta description only (v3.3) ----------

STORY_FIRST = """<html><head><title>Acme Plumbing | 24-hour Plumber in Pune</title>
<meta name="description" content="Acme Plumbing is a 24-hour plumber in Pune. Call us any time.">
</head><body><h1>Acme Plumbing</h1>
<p>Grow without limits, every single day of the week, all year long.</p>
<h2>Do you work at night?</h2><p>Yes.</p><h2>How much is a call-out?</h2><p>From 500.</p>
<h2>Do you fix water heaters?</h2><p>Yes.</p><h2>Which areas do you cover?</h2><p>Pune.</p>
<h2>Can I book online?</h2><p>Yes.</p></body></html>"""


def test_answer_only_in_meta_description_earns_half():
    report = with_changes(pages=[parse_html(STORY_FIRST, URL)])
    answer_issue = issue(report, "answer")
    assert answer_issue.points == 10
    assert report.answer_first.description_sentence == "Acme Plumbing is a 24-hour plumber in Pune."
    assert "search description says it" in answer_issue.detail
    assert report.score == 90


def test_answer_on_the_page_beats_the_description():
    report = score(perfect_inputs())
    assert report.answer_first.description_sentence == ""
    assert not any(i.id == "answer" for i in report.issues)


def test_description_about_something_else_does_not_count():
    html = STORY_FIRST.replace(
        "Acme Plumbing is a 24-hour plumber in Pune.", "Water is a precious resource."
    )
    report = with_changes(pages=[parse_html(html, URL)])
    assert issue(report, "answer").points == 20


# ---------- page titles: too long is half a problem (v3.3) ----------


def test_too_long_title_keeps_half_credit():
    long_title = "Acme Plumbing | 24-hour Plumber in Pune for Leaks, Heaters and Drains"
    html = PERFECT_HTML.replace("Acme Plumbing | 24-hour Plumber in Pune", long_title)
    report = with_changes(pages=[parse_html(html, URL)])
    assert len(long_title) > 65
    assert issue(report, "titles").points == 5
