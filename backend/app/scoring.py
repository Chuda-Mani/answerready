"""Score calculator: turns the check results into an AI readiness score and an issues list.

The AI readiness score (0-100) measures how easy a site makes it for AI tools to read,
understand and quote it. It is NOT a prediction of rankings or of appearing in any AI
tool: no AI company publishes how it picks sources. Plain rules, no AI: the same site
always gets the same score. There is no official standard for this; the weights below are
our own judgment, written down so anyone can check them (full list: docs/SCORING.md).

Scoring rules version 3.3. Two site types (see app/checks/profile.py), five areas each:

    Business site                           Personal site / portfolio
    Crawler access     20 (same for both)    search bots 13 (Googlebot 5), not noindex 5,
                                             training bots 2
    Structured data    25 FAQ schema 10,      Person profile schema 10, llms.txt 5,
                          llms.txt 5,          readable schema with no errors 10
                          readable schema 10
    Answer-first       20 words before the    same, and "Hi, I'm ..." intros count
                          first direct answer
                          (10 if only the meta
                          description has it)
    Details            15 business details    profile details: profile links 5, a way to
                          (schema)             contact you 5, Person schema details 5
    Coverage           20 questions on the    key sections (about, work, experience,
                          pages 10 (headings,  skills, contact) 10 + page titles 10
                          FAQ accordions, FAQ
                          schema shown on the
                          page) + titles 10

Promise: every lost point belongs to exactly one issue, so the issues' "+points"
always add up to 100 minus the score.

If these rules change, bump SCORING_VERSION so old and new scores are never mixed up.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from app.checks.answer_first import (
    AnswerFirstReport,
    check_answer_first,
    description_answer,
    name_keys,
)
from app.checks.llms_txt import LlmsTxtReport
from app.checks.profile import BUSINESS, PERSONAL, SECTION_NAMES, ProfileReport, check_profile
from app.checks.robots import CrawlerAccess, RobotsReport
from app.checks.schema import BusinessInfo, PersonInfo, StructuredDataReport
from app.checks.titles import TitleReport, check_titles
from app.parser import ParsedPage

SCORING_VERSION = "3.3"

_COMMON_START = [
    "This is an AI readiness score: how easy your site makes it for AI tools to read, "
    "understand and quote you. It is not a ranking and no tool can promise AI will cite you.",
    "Crawler access (20): search bots allowed in robots.txt (13, Google counts most), "
    "homepage allowed in search results (5), AI training bots (2).",
]
_COMMON_END = [
    "The score is calculated by fixed rules, not by AI, so the same site gets the same score. "
    "There is no official standard for this; our rules are published in full.",
]
# Shown on the report under "How we score", in plain words, for each site type.
HOW_WE_SCORE = {
    BUSINESS: [
        *_COMMON_START,
        "Structured data (25): FAQ schema (10), llms.txt (5), readable schema with no errors (10).",
        "Answer-first content (20): how soon your homepage says what you do (half points "
        "if only your search description says it).",
        "Business details (15): business schema with your name, a phone or email, and "
        "website, plus address and hours if customers visit you.",
        "Question coverage (20): questions answered on your pages, and clear page titles.",
        *_COMMON_END,
    ],
    PERSONAL: [
        *_COMMON_START,
        "Structured data (25): a Person profile schema (10), llms.txt (5), readable schema "
        "with no errors (10).",
        "Answer-first content (20): how soon your homepage says who you are and what you do "
        "(half points if only your search description says it).",
        "Profile details (15): links to your professional profiles (5), a way to contact "
        "you (5), and your role, profile links and photo in your Person schema (5).",
        "Sections and titles (20): clear About, Work, Experience, Skills and Contact sections "
        "(10), and clear page titles (10).",
        *_COMMON_END,
    ],
}

# Search bots: Google is by far the largest, so blocking it costs the most.
SEARCH_BOT_POINTS = {
    "Googlebot": 5,
    "Bingbot": 2,
    "OAI-SearchBot": 2,
    "PerplexityBot": 2,
    "Claude-SearchBot": 2,
}
# Answer-first: an answer only in the meta description (not on the page) earns half.
DESCRIPTION_ANSWER_POINTS = 10
# Business details: local businesses need address and hours; online-only ones don't.
LOCAL_FIELD_POINTS = {"name": 2, "address": 2, "telephone": 2, "opening_hours": 2, "url": 2}
# "contact" = a phone number, email or ContactPoint: online businesses don't all have a phone.
ONLINE_FIELD_POINTS = {"name": 4, "contact": 3, "url": 3}
# Person schema details (personal sites): name counts under "Structured data".
PERSON_FIELD_POINTS = {"job_title": 2, "same_as": 2, "image": 1}

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2}
FIELD_NAMES = {
    "name": "business name",
    "address": "address",
    "telephone": "phone number",
    "contact": "contact details (phone or email)",
    "opening_hours": "opening hours",
    "url": "website address",
}
PERSON_FIELD_NAMES = {
    "name": "name",
    "job_title": "role (jobTitle)",
    "same_as": "profile links (sameAs)",
    "image": "photo",
}
CATEGORY_LABELS = {
    BUSINESS: {"business": "Business details", "questions": "Question coverage"},
    PERSONAL: {"business": "Profile details", "questions": "Sections and titles"},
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
    id: str  # matches a fix type: robots, faq, llms, answer, business, person_schema, ...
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
    page_questions: list[str] = field(default_factory=list)  # questions visible on the pages
    site_type: str = BUSINESS
    profile: ProfileReport | None = None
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
    site_type: str = BUSINESS,
) -> ScoreReport:
    issues: list[Issue] = []
    personal = site_type == PERSONAL

    def lose(points: int, make_issue: Callable[[], Issue]) -> None:
        """Record lost points. The issue is only built when points were really lost."""
        if points > 0:
            issue = make_issue()
            issue.points = points
            issues.append(issue)

    # ----- 1. Crawler access (20), the same for every site -----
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
    llms_pts = 0
    if llms.found:
        llms_pts = 5 if (llms.has_title and llms.has_summary) else 3
    lose(5 - llms_pts, lambda: _llms_issue(llms))

    broken = sum(s.broken_json_ld_blocks for s in schemas)
    has_schema = any(s.types or s.faq or s.business or s.person for s in schemas)
    clean_pts = 10 if (has_schema and broken == 0) else 0
    business = best_business(schemas)
    person = best_person(schemas)

    if personal:
        person_pts = (10 if person.name else 5) if person else 0
        # Person schema details (role, profile links, photo) belong to "Profile details",
        # but with no Person schema at all they are lost along with it: one cause, one issue.
        detail_pts = (
            sum(pts for f, pts in PERSON_FIELD_POINTS.items() if getattr(person, f))
            if person
            else 0
        )
        if not has_schema:
            lose(25 - person_pts - clean_pts - detail_pts, lambda: _person_missing_issue(True))
        else:
            if broken:
                lose(10 - clean_pts, lambda: _schema_quality_issue(broken))
            if person is None:
                lose(15, lambda: _person_missing_issue(False))
            else:
                lose(15 - person_pts - detail_pts, lambda: _person_details_issue(person))
        structured_pts = person_pts + llms_pts + clean_pts
    else:
        faq = [item for s in schemas for item in s.faq]
        faq_pts = 10 if len(faq) >= 3 else 6 if faq else 0
        lose(10 - faq_pts, lambda: _faq_issue(len(faq)))
        lose(10 - clean_pts, lambda: _schema_quality_issue(broken))
        structured_pts = faq_pts + llms_pts + clean_pts

    # ----- 3. Answer-first (20) -----
    if pages:
        known_name = (
            (person.name if person else "") if personal else (business.name if business else "")
        )
        names = name_keys(pages[0], known_name)
        answer = check_answer_first(pages[0], names, first_person=personal)
    else:
        names, answer = [], AnswerFirstReport(None)
    answer_pts = _answer_points(answer.words_before_answer)
    if answer_pts < DESCRIPTION_ANSWER_POINTS and pages:
        # Second chance: the answer is in the meta description, not the page text.
        answer.description_sentence = description_answer(pages[0], names, first_person=personal)
        if answer.description_sentence:
            answer_pts = DESCRIPTION_ANSWER_POINTS
    lose(20 - answer_pts, lambda: _answer_issue(answer, personal))

    # ----- 4. Details (15) -----
    profile = check_profile(pages) if personal else None
    if personal:
        links = len(profile.profile_links)
        links_pts = 5 if links >= 2 else 3 if links == 1 else 0
        lose(5 - links_pts, lambda: _profile_links_issue(profile))
        contact_pts = 5 if profile.has_contact else 0
        lose(5 - contact_pts, _contact_issue)
        details_pts = links_pts + contact_pts + detail_pts
    else:
        details_pts = 0
        if business:
            table = LOCAL_FIELD_POINTS if business.is_local else ONLINE_FIELD_POINTS
            details_pts = 5 + sum(pts for f, pts in table.items() if getattr(business, f))
        lose(15 - details_pts, lambda: _business_issue(business))

    # ----- 5. Coverage (20) -----
    questions = _page_questions(pages, schemas)
    if personal:
        coverage_main = 2 * len(profile.sections_found)
        lose(10 - coverage_main, lambda: _sections_issue(profile))
    else:
        coverage_main = 2 * min(len(questions), 5)
        lose(10 - coverage_main, lambda: _questions_issue(len(questions)))

    titles = check_titles(pages)
    title_pts = round(10 * titles.credit / len(titles.pages)) if titles.pages else 0
    lose(10 - title_pts, lambda: _titles_issue(titles))
    coverage_pts = coverage_main + title_pts

    labels = CATEGORY_LABELS[PERSONAL if personal else BUSINESS]
    categories = [
        Category("crawlers", "Crawler access", crawler_pts, 20),
        Category("structured_data", "Structured data", structured_pts, 25),
        Category("answer_first", "Answer-first content", answer_pts, 20),
        Category("business", labels["business"], details_pts, 15),
        Category("questions", labels["questions"], coverage_pts, 20),
    ]
    issues.sort(key=lambda i: (SEVERITY_ORDER[i.severity], -i.points))
    return ScoreReport(
        score=sum(c.points for c in categories),
        categories=categories,
        issues=issues,
        answer_first=answer,
        titles=titles,
        page_questions=questions,
        site_type=PERSONAL if personal else BUSINESS,
        profile=profile,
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


def best_person(schemas: list[StructuredDataReport]) -> PersonInfo | None:
    found = [s.person for s in schemas if s.person]
    return max(found, key=_person_completeness) if found else None


def _person_completeness(person: PersonInfo) -> int:
    return bool(person.name) + sum(bool(getattr(person, f)) for f in PERSON_FIELD_POINTS)


def _page_questions(pages: list[ParsedPage], schemas: list[StructuredDataReport]) -> list[str]:
    """Unique questions a visitor can see on the pages, wherever the site puts them:
    headings ("<h2>Do you open on Sundays?</h2>"), click-to-open FAQ accordions and FAQ
    lists, and FAQ schema questions. A schema question only counts when its text is also
    on a page: questions hidden in code alone answer nobody (Google's FAQ rules say the
    same). The same question in two places counts once."""
    seen: dict[str, str] = {}

    def add(text: str) -> None:
        seen.setdefault(_question_key(text), text)

    for page in pages:
        for heading in page.headings:
            if heading.text.endswith("?"):
                add(heading.text)
        for question in page.faq_questions:
            add(question)
    visible_text = " ".join(_question_key(page.text) for page in pages)
    for schema in schemas:
        for item in schema.faq:
            key = _question_key(item.question)
            if key.endswith("?") and key in visible_text:
                add(item.question.strip())
    return list(seen.values())


def _question_key(text: str) -> str:
    """Lowercase, single spaces: so "Do you  deliver?" and "do you deliver?" match."""
    return re.sub(r"\s+", " ", text).strip().lower()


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
        "models know less about you.",
        0,
    )


def _faq_issue(faq_count: int) -> Issue:
    if faq_count == 0:
        return Issue(
            "faq",
            "high",
            "No FAQ structured data",
            "FAQ schema hands AI tools clean question-and-answer pairs they can quote. It's "
            "not required, but it's one of the clearest ways to answer customers' questions.",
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


def _answer_issue(answer: AnswerFirstReport, personal: bool = False) -> Issue:
    if answer.description_sentence:
        detail = (
            f'Your search description says it ("{answer.description_sentence}"), but the '
            "page itself doesn't, within its first 60 words. AI tools mostly quote what's "
            "written on the page, so put a sentence like that near the top."
        )
    elif answer.words_before_answer is None:
        if personal:
            detail = (
                "No sentence near the top of your homepage says who you are and what you do, "
                'such as "I\'m Priya Sharma, a UX designer in Pune." AI tools quote pages '
                "that answer in the first 40-60 words."
            )
        else:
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


def _questions_issue(found: int) -> Issue:
    return Issue(
        "questions",
        "medium",
        "Not enough question-and-answer sections",
        f"We found {found} clear question(s) on your pages (as headings or FAQ items). "
        "AI tools look for clear question-and-answer sections, such as an FAQ with 5 or "
        "more questions.",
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


# ----- personal sites -----


def _person_missing_issue(no_schema_at_all: bool) -> Issue:
    start = (
        "Your site has no structured data at all."
        if no_schema_at_all
        else ("Your site has no Person profile in its structured data.")
    )
    return Issue(
        "person_schema",
        "high",
        "No Person profile for AI tools",
        f"{start} A Person profile is a short hidden block with your name, role and links "
        "to your LinkedIn or GitHub. It tells AI tools exactly who you are, so they don't "
        "mix you up with someone else who has the same name.",
        0,
    )


def _person_details_issue(person: PersonInfo) -> Issue:
    missing = [PERSON_FIELD_NAMES["name"]] if not person.name else []
    missing += [PERSON_FIELD_NAMES[f] for f in PERSON_FIELD_POINTS if not getattr(person, f)]
    return Issue(
        "person_details",
        "medium",
        "Your Person profile is missing details",
        f"Your Person schema doesn't include your {_join(missing)}.",
        0,
    )


def _profile_links_issue(profile: ProfileReport) -> Issue:
    found = (
        f"only a link to your {profile.profile_links[0]} profile"
        if profile.profile_links
        else "no links to your professional profiles"
    )
    return Issue(
        "profile_links",
        "medium",
        "Few links to your professional profiles",
        f"Your homepage has {found}. Links to LinkedIn, GitHub or similar help AI tools "
        "confirm who you are and connect your site to your work.",
        0,
    )


def _contact_issue() -> Issue:
    return Issue(
        "contact",
        "medium",
        "No clear way to contact you",
        "We found no email link or contact section. People, and AI tools asked how to "
        "reach you, need one clear way to get in touch.",
        0,
    )


def _sections_issue(profile: ProfileReport) -> Issue:
    missing = [SECTION_NAMES[key] for key in profile.sections_missing]
    return Issue(
        "sections",
        "medium",
        "Some key sections are missing",
        f"We couldn't find a clear {_join(missing)} section. AI tools answer questions like "
        '"what has this person worked on?" from clearly labelled sections.',
        0,
    )
