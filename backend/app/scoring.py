"""Score calculator: turns the check results into an AI readiness score and an issues list.

The AI readiness score (0-100) measures how easy a site makes it for AI tools to read,
understand and quote it. It is NOT a prediction of rankings or of appearing in any AI
tool: no AI company publishes how it picks sources. Plain rules, no AI: the same site
always gets the same score.

Five areas (weights from CLAUDE.md), scoring rules version 2 (full list: docs/SCORING.md):
    Crawler access     20   search bots 13 (Googlebot 5, others 2), homepage not noindex 5,
                            training bots 2
    Structured data    25   FAQ schema 17, llms.txt 3, valid schema with no broken blocks 5
    Answer-first       20   by words before the first direct answer on the homepage
    Business details   15   5 for business schema + 10 for details (local: name, address,
                            phone, hours, url 2 each; online: name 4, phone 3, url 3)
    Question coverage  20   2 per question answered as a heading (max 10) + good titles (max 10)

Promise: every lost point belongs to exactly one issue, so the issues' "+points"
always add up to 100 minus the score.

If these rules change, bump SCORING_VERSION so old and new scores are never mixed up.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from app.checks.answer_first import AnswerFirstReport, check_answer_first, name_keys
from app.checks.llms_txt import LlmsTxtReport
from app.checks.robots import CrawlerAccess, RobotsReport
from app.checks.schema import BusinessInfo, StructuredDataReport
from app.checks.titles import TitleReport, check_titles
from app.parser import ParsedPage

SCORING_VERSION = "2"

# Shown on the report under "How we score", in plain words.
HOW_WE_SCORE = [
    "This is an AI readiness score: how easy your site makes it for AI tools to read, "
    "understand and quote you. It is not a ranking and no tool can promise AI will cite you.",
    "Crawler access (20): search bots allowed in robots.txt (13, Google counts most), "
    "homepage allowed in search results (5), AI training bots (2).",
    "Structured data (25): FAQ schema (17), llms.txt (3), readable schema with no errors (5).",
    "Answer-first content (20): how soon your homepage says what you do.",
    "Business details (15): business schema with your name, phone and website, plus address "
    "and hours if customers visit you.",
    "Question coverage (20): questions answered on your pages, and clear page titles.",
    "The score is calculated by fixed rules, not by AI, so the same site gets the same score.",
]

# Search bots: Google is by far the largest, so blocking it costs the most.
SEARCH_BOT_POINTS = {
    "Googlebot": 5,
    "Bingbot": 2,
    "OAI-SearchBot": 2,
    "PerplexityBot": 2,
    "Claude-SearchBot": 2,
}
# Business details: local businesses need address and hours; online-only ones don't.
LOCAL_FIELD_POINTS = {"name": 2, "address": 2, "telephone": 2, "opening_hours": 2, "url": 2}
ONLINE_FIELD_POINTS = {"name": 4, "telephone": 3, "url": 3}

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2}
FIELD_NAMES = {
    "name": "business name",
    "address": "address",
    "telephone": "phone number",
    "opening_hours": "opening hours",
    "url": "website address",
}


@dataclass
class Category:
    key: str
    label: str
    points: int
    max_points: int

    @property
    def percent(self) -> int:
        """0-100, for the bars in the report."""
        return round(100 * self.points / self.max_points)


@dataclass
class Issue:
    id: str  # matches a fix type in step 3: robots, faq, llms, answer, business, titles, ...
    severity: str  # "critical", "high" or "medium"
    title: str
    detail: str
    points: int  # how much the score rises when this is fixed


@dataclass
class ScoreReport:
    score: int
    categories: list[Category]
    issues: list[Issue]
    answer_first: AnswerFirstReport
    titles: TitleReport
    question_headings: list[str] = field(default_factory=list)
    version: str = SCORING_VERSION

    @property
    def grade(self) -> str:
        if self.score >= 70:
            return "AI can quote you"
        if self.score >= 45:
            return "AI quotes you sometimes"
        return "AI tools struggle to quote you"


# ---------- the calculator ----------


def compute_score(
    pages: list[ParsedPage],  # homepage first
    schemas: list[StructuredDataReport],  # one per page, same order
    robots: RobotsReport,
    llms: LlmsTxtReport,
) -> ScoreReport:
    issues: list[Issue] = []

    def lose(points: int, make_issue: Callable[[], Issue]) -> None:
        """Record lost points. The issue is only built when points were really lost."""
        if points > 0:
            issue = make_issue()
            issue.points = points
            issues.append(issue)

    # ----- 1. Crawler access (20) -----
    search_bots = robots.in_group("search")
    training_bots = robots.in_group("training")
    search_pts = sum(SEARCH_BOT_POINTS.get(c.bot, 0) for c in search_bots if c.allowed)
    training_allowed = sum(c.allowed for c in training_bots)
    training_pts = 2 if training_allowed == len(training_bots) else 1 if training_allowed else 0
    if robots.status == "unreachable":  # one cause, one issue
        lose(15 - search_pts - training_pts, _robots_unreachable_issue)
    else:
        lose(13 - search_pts, lambda: _search_bots_issue(search_bots))
        lose(2 - training_pts, lambda: _training_bots_issue(training_bots))

    noindex = bool(pages) and is_noindex(pages[0].meta_robots)
    index_pts = 0 if noindex else 5
    lose(5 - index_pts, _noindex_issue)
    crawler_pts = search_pts + training_pts + index_pts

    # ----- 2. Structured data (25) -----
    faq = [item for s in schemas for item in s.faq]
    faq_pts = 17 if len(faq) >= 3 else 11 if faq else 0
    lose(17 - faq_pts, lambda: _faq_issue(len(faq)))

    llms_pts = 0
    if llms.found:
        llms_pts = 3 if (llms.has_title and llms.has_summary) else 2
    lose(3 - llms_pts, lambda: _llms_issue(llms))

    broken = sum(s.broken_json_ld_blocks for s in schemas)
    has_schema = any(s.types or s.faq or s.business for s in schemas)
    clean_pts = 5 if (has_schema and broken == 0) else 0
    lose(5 - clean_pts, lambda: _schema_quality_issue(broken))
    structured_pts = faq_pts + llms_pts + clean_pts

    # ----- 3. Answer-first (20) -----
    business = best_business(schemas)  # its name helps spot the business's own answer
    if pages:
        names = name_keys(pages[0], business.name if business else "")
        answer = check_answer_first(pages[0], names)
    else:
        answer = AnswerFirstReport(None)
    answer_pts = _answer_points(answer.words_before_answer)
    lose(20 - answer_pts, lambda: _answer_issue(answer))

    # ----- 4. Business details (15) -----
    business_pts = 0
    if business:
        table = LOCAL_FIELD_POINTS if business.is_local else ONLINE_FIELD_POINTS
        business_pts = 5 + sum(pts for f, pts in table.items() if getattr(business, f))
    lose(15 - business_pts, lambda: _business_issue(business))

    # ----- 5. Question coverage (20) -----
    questions = _question_headings(pages)
    question_pts = 2 * min(len(questions), 5)
    lose(
        10 - question_pts,
        lambda: Issue(
            "questions",
            "medium",
            "Few questions are answered on your pages",
            f"Your pages answer {len(questions)} question(s) as headings. AI tools look for "
            "clear question-and-answer sections, such as an FAQ with 5 or more questions.",
            0,
        ),
    )

    titles = check_titles(pages)
    title_pts = round(10 * titles.good_count / len(titles.pages)) if titles.pages else 0
    lose(10 - title_pts, lambda: _titles_issue(titles))
    coverage_pts = question_pts + title_pts

    categories = [
        Category("crawlers", "Crawler access", crawler_pts, 20),
        Category("structured_data", "Structured data", structured_pts, 25),
        Category("answer_first", "Answer-first content", answer_pts, 20),
        Category("business", "Business details", business_pts, 15),
        Category("questions", "Question coverage", coverage_pts, 20),
    ]
    issues.sort(key=lambda i: (SEVERITY_ORDER[i.severity], -i.points))
    return ScoreReport(
        score=sum(c.points for c in categories),
        categories=categories,
        issues=issues,
        answer_first=answer,
        titles=titles,
        question_headings=questions,
    )


# ---------- helpers ----------


def _answer_points(words_before: int | None) -> int:
    if words_before is None:
        return 0
    if words_before <= 60:
        return 20
    if words_before <= 120:
        return 12
    if words_before <= 200:
        return 6
    return 0


def is_noindex(meta_robots: str) -> bool:
    """'noindex' (or 'none', which means noindex + nofollow) in a robots meta tag."""
    tokens = re.split(r"[\s,]+", meta_robots.lower())
    return "noindex" in tokens or "none" in tokens


def best_business(schemas: list[StructuredDataReport]) -> BusinessInfo | None:
    found = [s.business for s in schemas if s.business]
    return max(found, key=lambda b: b.completeness) if found else None


def _question_headings(pages: list[ParsedPage]) -> list[str]:
    """Unique headings phrased as questions, across all pages."""
    seen: dict[str, str] = {}
    for page in pages:
        for heading in page.headings:
            if heading.text.endswith("?"):
                seen.setdefault(heading.text.lower(), heading.text)
    return list(seen.values())


def _join(items: list[str]) -> str:
    """['a', 'b', 'c'] -> 'a, b and c'"""
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


# ---------- issue wording ----------


def _robots_unreachable_issue() -> Issue:
    return Issue(
        "robots",
        "critical",
        "Your robots.txt could not be loaded",
        "Your server gave an error for /robots.txt. When that happens, search and AI "
        "crawlers may treat the whole site as off-limits.",
        0,
    )


def _noindex_issue() -> Issue:
    return Issue(
        "noindex",
        "critical",
        "Your homepage asks not to be listed",
        'Your homepage has a "noindex" robots tag. It tells Google, Bing and AI search tools '
        "not to list the page at all, so they won't show or quote it.",
        0,
    )


def _schema_quality_issue(broken: int) -> Issue:
    if broken:
        return Issue(
            "schema_broken",
            "high",
            "Some structured data is broken",
            f"{broken} block(s) of structured data have typing mistakes, so AI tools "
            "can't read them at all.",
            0,
        )
    return Issue(
        "schema_none",
        "medium",
        "No structured data at all",
        "Your pages have no structured data (schema), the hidden facts machines read "
        "directly. Adding even basic business schema helps AI tools understand you.",
        0,
    )


def _search_bots_issue(search_bots: list[CrawlerAccess]) -> Issue:
    blocked = [c for c in search_bots if not c.allowed]
    return Issue(
        "robots",
        "critical",
        "AI search crawlers are blocked",
        f"Your robots.txt stops {_join([c.bot for c in blocked])} from reading the site. "
        f"That keeps your pages out of {_join([c.product for c in blocked])}, so those "
        "tools can't find or quote you.",
        0,
    )


def _training_bots_issue(training_bots: list[CrawlerAccess]) -> Issue:
    blocked = [c for c in training_bots if not c.allowed]
    return Issue(
        "robots_training",
        "medium",
        "AI training crawlers are blocked",
        f"Your robots.txt blocks {_join([c.bot for c in blocked])}. This does not remove you "
        "from AI search, and blocking training is a valid choice. It can mean future AI "
        "models know less about your business.",
        0,
    )


def _faq_issue(faq_count: int) -> Issue:
    if faq_count == 0:
        return Issue(
            "faq",
            "critical",
            "No FAQ structured data",
            "AI tools look for FAQ schema to find clean question-and-answer pairs. "
            "Your site has none.",
            0,
        )
    return Issue(
        "faq",
        "medium",
        "Only a few FAQs in structured data",
        f"Your FAQ schema has {faq_count} question(s). 3 or more gives AI tools "
        "more answers to quote.",
        0,
    )


def _llms_issue(llms: LlmsTxtReport) -> Issue:
    if llms.found:
        missing = [
            name
            for name, ok in (("a title line", llms.has_title), ("a summary line", llms.has_summary))
            if not ok
        ]
        return Issue(
            "llms",
            "medium",
            "Your llms.txt is incomplete",
            f"Your llms.txt is missing {_join(missing)}, which help AI tools understand "
            "the site at a glance.",
            0,
        )
    return Issue(
        "llms",
        "medium",
        "No llms.txt file",
        "llms.txt is a new, short summary file that tells AI tools what your site is about "
        "and which pages matter. Not every AI tool reads it yet, but it takes minutes to add.",
        0,
    )


def _answer_issue(answer: AnswerFirstReport) -> Issue:
    if answer.words_before_answer is None:
        detail = (
            "No sentence on your homepage clearly says what your business is or does. "
            "AI tools quote pages that answer in the first 40-60 words."
        )
    else:
        detail = (
            f"The first direct answer on your homepage comes after about "
            f"{answer.words_before_answer} words. AI tools prefer pages that answer "
            "in the first 40-60 words."
        )
    return Issue("answer", "high", "Answers are buried in long text", detail, 0)


def _business_issue(business: BusinessInfo | None) -> Issue:
    if business is None:
        return Issue(
            "business",
            "high",
            "Business details are unclear to AI",
            "There is no Organization or LocalBusiness schema, so AI tools can't be sure of "
            "your name, address, phone number and hours.",
            0,
        )
    missing = [FIELD_NAMES[f] for f in business.missing_fields]
    return Issue(
        "business",
        "medium",
        "Some business details are missing",
        f"Your business schema doesn't include your {_join(missing)}.",
        0,
    )


def _titles_issue(titles: TitleReport) -> Issue:
    bad = [p for p in titles.pages if not p.is_good]
    examples = ", ".join(f'"{p.title}"' if p.title else "(no title)" for p in bad[:3])
    return Issue(
        "titles",
        "medium",
        "Page titles don't match real questions",
        f"{len(bad)} of {len(titles.pages)} page titles are vague, missing, too long or "
        f"repeated (for example {examples}). Titles should say what the page answers.",
        0,
    )
