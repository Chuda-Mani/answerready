"""Audit runner: runs every check on a site and returns one report, ready to send as JSON.

Order (each step is reported through `on_progress` for the scanning screen):
    1. crawlers  robots.txt and llms.txt
    2. pages     homepage + up to 15 internal pages
    3. schema    structured data on every page
    4. score     score, areas and issues
    5. questions questions people ask AI about the business (only if AI is set up)
    6. fixes     ready-to-paste fixes: code writes some, AI drafts the rest (checked by code)

The result's "status" is:
    "done"     full report
    "blocked"  the site blocked our check, or its robots.txt forbids bots (we say so honestly)
    "failed"   the site couldn't be reached or isn't a web page
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict

import httpx

from app.ai.client import AIClient, AIError
from app.ai.fixes import generate_ai_fixes
from app.ai.questions import QuestionsError, generate_questions
from app.checks.llms_txt import LlmsTxtReport, check_llms_txt, llms_txt_url_for
from app.checks.profile import SITE_TYPE_LABELS, SITE_TYPES, SiteType, detect_site_type
from app.checks.robots import RobotsReport, check_robots, is_allowed
from app.checks.schema import check_structured_data
from app.crawler import OUR_BOT, SiteNotReadable, crawl_site
from app.fetcher import Resolver, make_client, normalize_url, resolve_host
from app.fixes import build_code_fixes
from app.scoring import HOW_WE_SCORE, SCORING_VERSION, best_business, best_person, compute_score

STEPS = [
    ("crawlers", "Checking AI crawler access"),
    ("pages", "Reading pages"),
    ("schema", "Reading structured data"),
    ("score", "Calculating score"),
    ("questions", "Finding questions people ask AI"),
    ("fixes", "Writing fixes"),
]

JS_WARNING = (
    "This site seems to build its pages with JavaScript. We read pages the way simple "
    "crawlers do, without running scripts, so some content or schema may be missing from "
    "this report. Many AI crawlers also don't run JavaScript, so that content may be "
    "invisible to them too."
)

ProgressCallback = Callable[[str], None]


async def run_audit(
    url: str,
    *,
    client: httpx.AsyncClient | None = None,
    resolver: Resolver = resolve_host,
    on_progress: ProgressCallback | None = None,
    ai: AIClient | None = None,
    site_type: str = "auto",
) -> dict:
    """Audit one website. Raises BlockedURLError only for addresses we refuse to check.

    With `ai`, the report also lists the questions people ask AI about the business.
    Without it (or if the AI fails), everything else still works.
    site_type: "auto" (decided by our rules), or "business" / "personal" when the visitor
    asked for a check under a type of their choice.
    """
    start_url = normalize_url(url)
    progress = on_progress or (lambda step: None)
    own_client = client is None
    if client is None:
        client = make_client()
    try:
        progress("crawlers")
        # robots.txt first: it decides what our own bot may read, llms.txt included.
        robots = await check_robots(start_url, client=client, resolver=resolver)
        llms_url = llms_txt_url_for(start_url)
        if is_allowed(robots.groups, OUR_BOT, "/llms.txt"):
            llms = await check_llms_txt(start_url, client=client, resolver=resolver)
        else:
            llms = LlmsTxtReport(llms_url, "not_checked")

        progress("pages")
        try:
            crawl = await crawl_site(start_url, robots, client=client, resolver=resolver)
        except SiteNotReadable as exc:
            status = "failed" if exc.reason == "unreachable" else "blocked"
            return {
                "status": status,
                "reason": exc.reason,
                "message": exc.message,
                "url": start_url,
                "crawlers": _crawlers(robots),
                "robots_status": robots.status,
            }
    finally:
        if own_client:
            await client.aclose()

    progress("schema")
    schemas = [check_structured_data(c.html, c.page.url) for c in crawl.pages]

    progress("score")
    pages = [c.page for c in crawl.pages]
    if site_type in SITE_TYPES:
        kind = SiteType(site_type, ["You chose this type."])
    else:
        kind = detect_site_type(pages, schemas)
    report = compute_score(pages, schemas, robots, llms, site_type=kind.kind)
    business = best_business(schemas)
    person = best_person(schemas)

    if ai is None or not ai.configured:
        questions = {"status": "skipped", "message": "AI is not set up."}
    else:
        progress("questions")
        try:
            questions = (
                await generate_questions(ai, pages, schemas, business, site_type=kind.kind)
            ).to_dict()
        except (AIError, QuestionsError):
            questions = {
                "status": "unavailable",
                "message": "We couldn't list the questions this time. Your score and issues "
                "are complete; try again later for the questions.",
            }

    issue_ids = [issue.id for issue in report.issues]
    fixes = build_code_fixes(
        issue_ids,
        pages,
        robots,
        business,
        broken_blocks=sum(s.broken_json_ld_blocks for s in schemas),
        summary_sentence=report.answer_first.answer_sentence,
        local_hint=questions.get("local"),
        person=person,
        profile=report.profile,
    )
    if ai is None or not ai.configured:
        ai_fixes_status = "skipped"
    else:
        progress("fixes")
        try:
            fixes += await generate_ai_fixes(
                ai,
                issue_ids,
                pages,
                schemas,
                business,
                report.titles,
                questions,
                site_type=kind.kind,
                person=person,
            )
            ai_fixes_status = "done"
        except AIError:
            ai_fixes_status = "unavailable"
    # Same order as the issues: most serious first.
    position = {issue_id: n for n, issue_id in enumerate(issue_ids)}
    fixes.sort(key=lambda fix: min(position.get(i, len(position)) for i in fix.issue_ids))
    return {
        "status": "done",
        "url": start_url,
        "final_url": pages[0].url,
        "scoring_version": SCORING_VERSION,
        "site_type": kind.kind,  # "business" or "personal"
        "site_type_label": SITE_TYPE_LABELS[kind.kind],
        "site_type_reasons": kind.reasons,
        "site_type_chosen": site_type in SITE_TYPES,  # True = the visitor picked it
        "score": report.score,
        "grade": report.grade,
        "categories": [{**asdict(c), "percent": c.percent} for c in report.categories],
        "issues": [asdict(i) for i in report.issues],
        "warnings": [JS_WARNING] if crawl.js_warning else [],
        "pages_read": len(pages),
        "pages_skipped": crawl.skipped,
        "crawlers": _crawlers(robots),
        "robots_status": robots.status,
        "llms_txt": {
            "status": llms.status,
            "has_title": llms.has_title,
            "has_summary": llms.has_summary,
            "link_count": llms.link_count,
        },
        "business": (
            {**asdict(business), "missing_fields": business.missing_fields} if business else None
        ),
        "person": asdict(person) if person else None,
        "profile": (
            {**asdict(report.profile), "sections_missing": report.profile.sections_missing}
            if report.profile
            else None
        ),
        "faq": [asdict(item) for s in schemas for item in s.faq],
        "schema_types": sorted({t for s in schemas for t in s.types}),
        "answer_first": {
            "words_before_answer": report.answer_first.words_before_answer,
            "answer_sentence": report.answer_first.answer_sentence,
            "is_answer_first": report.answer_first.is_answer_first,
            "description_sentence": report.answer_first.description_sentence,
        },
        "titles": [asdict(t) for t in report.titles.pages],
        "page_questions": report.page_questions,
        "questions": questions,
        "fixes": [asdict(fix) for fix in fixes],
        "ai_fixes_status": ai_fixes_status,  # "done", "skipped" (no AI) or "unavailable"
        "how_we_score": HOW_WE_SCORE[kind.kind],
    }


def _crawlers(robots: RobotsReport) -> list[dict]:
    return [
        {"bot": c.bot, "product": c.product, "group": c.group, "allowed": c.allowed}
        for c in robots.crawlers
    ]
