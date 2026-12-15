"""Ready-to-paste fixes written by code (no AI): robots.txt, noindex, business schema,
llms.txt and broken schema, and for personal sites a Person profile, profile links, a
contact section and missing sections. The AI-written fixes (FAQ answers, answer-first
paragraph, page titles) live in app/ai/fixes.py.

Rules:
- Never invent facts. Anything we didn't find on the site becomes a [placeholder] the
  owner fills in, and every fix lists its placeholders.
- Every fix is checked by our own checkers before it's shown: generated schema must pass
  the schema check, llms.txt must pass the llms.txt check.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from app.checks.llms_txt import evaluate_llms_txt
from app.checks.profile import SECTION_NAMES, ProfileReport
from app.checks.robots import RobotsReport
from app.checks.schema import BusinessInfo, PersonInfo, check_structured_data
from app.checks.titles import GENERIC_TITLES
from app.parser import ParsedPage

# "[your phone number]" is a placeholder; "[Prices](https://...)" is a Markdown link, not one.
PLACEHOLDER = re.compile(r"\[[^\[\]\n]{2,80}\](?!\()")
MAX_LLMS_PAGES = 10


@dataclass
class Fix:
    id: str  # robots, noindex, business_schema, llms, schema_broken, faq_schema, answer, titles
    issue_ids: list[str]  # the issues this fix solves
    title: str
    where: str  # where to paste it, in plain words
    code: str  # the ready-to-paste text
    written_by: str = "code"  # "code" or "ai"
    placeholders: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.placeholders:
            found = PLACEHOLDER.findall(self.code)
            self.placeholders = list(dict.fromkeys(found))  # unique, in order


# ---------- helpers ----------


def site_origin(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}"


def business_name(
    pages: list[ParsedPage], business: BusinessInfo | None, fallback: str = "[your business name]"
) -> str:
    """The business name from schema, else the first non-generic part of the homepage title
    ("Home - Acme Bakery" -> "Acme Bakery", "Welcome to Python.org" -> "Python.org")."""
    if business and business.name:
        return business.name
    if pages and pages[0].title:
        for part in re.split(r"\s+[|\-–—·•]\s+|:\s+", pages[0].title):
            name = re.sub(
                r"^(welcome to|home page|homepage|home)\b[\s:,-]*", "", part.strip(), flags=re.I
            )
            if name and name.lower() not in GENERIC_TITLES:
                return name
    return fallback


def person_name(pages: list[ParsedPage], person: PersonInfo | None) -> str:
    """The person's name from their Person schema, else from the homepage title."""
    if person and person.name:
        return person.name
    return business_name(pages, None, fallback="[your name]")


def jsonld_script(data: dict) -> str:
    body = json.dumps(data, indent=2, ensure_ascii=False)
    return f'<script type="application/ld+json">\n{body}\n</script>'


# ---------- the fixes ----------


def robots_fix(robots: RobotsReport, site_url: str) -> Fix | None:
    robots_url = f"{site_origin(site_url)}/robots.txt"
    if robots.status == "unreachable":
        return Fix(
            "robots",
            ["robots"],
            "Make your robots.txt load",
            f"Your server gives an error for {robots_url}. Make that address return this "
            "plain-text file (even an empty file is fine):",
            "User-agent: *\nAllow: /\n",
        )
    blocked_search = [c.bot for c in robots.in_group("search") if not c.allowed]
    blocked_training = [c.bot for c in robots.in_group("training") if not c.allowed]
    if not blocked_search and not blocked_training:
        return None

    lines = []
    if blocked_search:
        lines.append("# Let AI search tools read the site (added by ReadMySite)")
        for bot in blocked_search:
            lines += [f"User-agent: {bot}", "Allow: /", ""]
    if blocked_training:
        lines.append("# Optional: also allow AI training bots. This is a business choice;")
        lines.append("# remove the # at the start of the lines below to allow them.")
        for bot in blocked_training:
            lines += [f"# User-agent: {bot}", "# Allow: /", "#"]
    issue_ids = (["robots"] if blocked_search else []) + (
        ["robots_training"] if blocked_training else []
    )
    return Fix(
        "robots",
        issue_ids,
        "Allow AI search crawlers",
        f"Add these lines to the end of {robots_url}. If these bots already have rules "
        "there, replace those rules with these.",
        "\n".join(lines).rstrip("#\n") + "\n",
    )


def noindex_fix(homepage: ParsedPage) -> Fix:
    return Fix(
        "noindex",
        ["noindex"],
        "Let search engines list your homepage",
        "Remove this tag from the <head> section of your homepage's HTML. In WordPress, "
        'also check Settings > Reading > "Discourage search engines" is unticked.',
        f'<meta name="robots" content="{homepage.meta_robots}">',
    )


def business_schema_fix(
    pages: list[ParsedPage],
    business: BusinessInfo | None,
    issue_ids: list[str],
    local_hint: bool | None = None,  # from the AI: do customers visit? None = unknown
) -> Fix | None:
    site_url = pages[0].url if pages else ""
    if business:
        schema_type, is_local = business.type, business.is_local
    elif local_hint is False:
        schema_type, is_local = "Organization", False
    else:
        schema_type, is_local = "LocalBusiness", True
    data: dict = {
        "@context": "https://schema.org",
        "@type": schema_type,
        "name": business_name(pages, business),
        "url": (business.url if business and business.url else site_origin(site_url) + "/"),
    }
    if business and not business.telephone and business.email and not business.is_local:
        data["email"] = business.email  # online businesses may be reached by email instead
    else:
        data["telephone"] = (
            business.telephone if business and business.telephone else "[your phone number]"
        )
    if is_local:
        data["address"] = (
            business.address if business and business.address else "[your full address]"
        )
        hours = business.opening_hours if business else ""
        if not hours:
            data["openingHours"] = "[your opening hours, e.g. Mo-Sa 09:00-19:00]"
        elif not hours.startswith("listed"):
            data["openingHours"] = hours
        # (hours written as openingHoursSpecification are already fine: left out here)

    code = jsonld_script(data)
    if not check_structured_data(code, site_url).has_business:
        return None  # never show a fix our own checker can't read
    if business:
        tip = ""
    elif is_local:
        tip = (
            ' Change "LocalBusiness" to a more exact type if one fits, such as Dentist, '
            "Restaurant or AccountingService (see schema.org)."
        )
    else:
        tip = ' Change "Organization" to a more exact type if one fits, such as OnlineStore.'
    return Fix(
        "business_schema",
        issue_ids,
        "Add your business details schema" if not business else "Complete your business schema",
        "Paste inside the <head> of every page (in WordPress, an SEO plugin or a header "
        f"code plugin can add it site-wide). Replace any [brackets] with your details.{tip}",
        code,
    )


def llms_fix(
    pages: list[ParsedPage],
    business: BusinessInfo | None,
    summary_sentence: str,
    name: str = "",
) -> Fix | None:
    if not pages:
        return None
    name = name or business_name(pages, business)
    summary = summary_sentence or pages[0].meta_description
    if not summary:
        summary = "[one sentence: what you do, for whom, and where]"
    lines = [f"# {name}", "", f"> {summary}", "", "## Key pages"]
    chosen = pages[:MAX_LLMS_PAGES]
    descriptions = Counter(p.meta_description for p in chosen if p.meta_description)
    for page in chosen:
        label = page.title or urlsplit(page.url).path or page.url
        # A description shared by many pages says nothing about this one: leave it out.
        unique = descriptions[page.meta_description] == 1
        description = page.meta_description[:120] if unique else ""
        lines.append(f"- [{label}]({page.url})" + (f": {description}" if description else ""))
    code = "\n".join(lines) + "\n"

    has_title, has_summary, _ = evaluate_llms_txt(code)
    if not (has_title and has_summary):
        return None
    return Fix(
        "llms",
        ["llms"],
        "Create an llms.txt file",
        f"Save this as a plain-text file at {site_origin(pages[0].url)}/llms.txt",
        code,
    )


def schema_broken_fix(broken_blocks: int) -> Fix:
    return Fix(
        "schema_broken",
        ["schema_broken"],
        "Repair broken structured data",
        'Find each <script type="application/ld+json"> block in your page\'s HTML and paste '
        "it into https://validator.schema.org to see the exact mistake.",
        f"{broken_blocks} block(s) of structured data can't be read. Common causes:\n"
        '- a comma after the last item, like {"name": "Acme",}\n'
        "- a missing comma between two items\n"
        "- straight quotes replaced by curly quotes (“ ”) by a text editor",
    )


# ---------- personal sites ----------


def person_schema_fix(
    pages: list[ParsedPage],
    person: PersonInfo | None,
    profile: ProfileReport | None,
    issue_ids: list[str],
) -> Fix | None:
    """A Person profile built from what the site already shows; gaps become placeholders."""
    if not pages:
        return None
    same_as = (
        (person.same_as if person and person.same_as else None)
        or (profile.profile_urls if profile and profile.profile_urls else None)
        or ["[your LinkedIn profile link]", "[your GitHub profile link]"]
    )
    data = {
        "@context": "https://schema.org",
        "@type": "Person",
        "name": person_name(pages, person),
        "url": f"{site_origin(pages[0].url)}/",
        "jobTitle": (person.job_title if person and person.job_title else "")
        or "[your role, e.g. Python developer]",
        "sameAs": same_as,
        "image": (person.image if person and person.image else "") or "[link to a photo of you]",
    }
    code = jsonld_script(data)
    # Our own schema check must recognise it as a named Person, with no broken blocks.
    report = check_structured_data(code, pages[0].url)
    if report.broken_json_ld_blocks or not (report.person and report.person.name):
        return None
    return Fix(
        "person_schema",
        issue_ids,
        "Add a Person profile" if not person else "Complete your Person profile",
        "Paste inside the <head> of your homepage (in most site builders: Settings, then "
        "custom code or header code). Replace any [brackets] and keep the quotes around them.",
        code,
    )


def profile_links_fix(profile: ProfileReport) -> Fix:
    wanted = [site for site in ("LinkedIn", "GitHub") if site not in profile.profile_links]
    wanted = wanted or ["X", "Medium"]
    lines = [f'<a href="[your {site} profile link]" rel="me">{site}</a>' for site in wanted]
    return Fix(
        "profile_links",
        ["profile_links"],
        "Link to your professional profiles",
        'Add these links to your homepage, for example in the header or footer. rel="me" tells '
        "machines these profiles belong to you. Use whichever profiles you actually keep up.",
        "\n".join(lines),
    )


def contact_fix() -> Fix:
    code = (
        '<section id="contact">\n'
        "  <h2>Contact</h2>\n"
        '  <p>Email me at <a href="mailto:[your email]">[your email]</a>.</p>\n'
        "</section>"
    )
    return Fix(
        "contact",
        ["contact"],
        "Add a contact section",
        "Add this near the end of your homepage, and a Contact link in your menu.",
        code,
    )


SECTION_TEMPLATES = {
    "about": "[2-3 sentences: who you are, what you do, and where]",
    "work": "[your best 3 projects: name, what it does, your role, a link]",
    "experience": "[your roles: title, organisation, dates, one line on what you did]",
    "skills": "[the tools and skills you use most]",
    "contact": "[your email address, or a link to a contact form]",
}


def sections_fix(profile: ProfileReport, skip: tuple[str, ...] = ()) -> Fix | None:
    missing = [key for key in profile.sections_missing if key not in skip]
    if not missing:
        return None
    blocks = [
        f'<section id="{key}">\n  <h2>{SECTION_NAMES[key]}</h2>\n'
        f"  <p>{SECTION_TEMPLATES[key]}</p>\n</section>"
        for key in missing
    ]
    return Fix(
        "sections",
        ["sections"],
        "Add the missing sections",
        "Add these sections to your homepage (or as pages linked from your menu), each with "
        "a clear heading. Replace the [brackets] with your own words.",
        "\n\n".join(blocks),
    )


# ---------- all code-written fixes for one report ----------


def build_code_fixes(
    issue_ids: list[str],
    pages: list[ParsedPage],
    robots: RobotsReport,
    business: BusinessInfo | None,
    broken_blocks: int,
    summary_sentence: str = "",
    local_hint: bool | None = None,
    *,
    person: PersonInfo | None = None,
    profile: ProfileReport | None = None,
) -> list[Fix]:
    """Fixes for the issues in `issue_ids` that code can write on its own."""
    fixes: list[Fix | None] = []
    site_url = pages[0].url if pages else ""
    person_issues = [i for i in issue_ids if i in ("person_schema", "person_details")]
    if person_issues:
        fixes.append(person_schema_fix(pages, person, profile, person_issues))
    if "profile_links" in issue_ids and profile:
        fixes.append(profile_links_fix(profile))
    if "contact" in issue_ids:
        fixes.append(contact_fix())
    if "sections" in issue_ids and profile:
        # The contact fix already adds a Contact section; don't hand out two.
        skip = ("contact",) if "contact" in issue_ids else ()
        fixes.append(sections_fix(profile, skip))
    if {"robots", "robots_training"} & set(issue_ids):
        fixes.append(robots_fix(robots, site_url))
    if "noindex" in issue_ids and pages:
        fixes.append(noindex_fix(pages[0]))
    business_issues = [i for i in issue_ids if i in ("business", "schema_none")]
    if business_issues and pages:
        fixes.append(business_schema_fix(pages, business, business_issues, local_hint))
    if "llms" in issue_ids:
        name = person_name(pages, person) if profile is not None else ""
        fixes.append(llms_fix(pages, business, summary_sentence, name))
    if "schema_broken" in issue_ids:
        fixes.append(schema_broken_fix(broken_blocks))
    return [f for f in fixes if f is not None]
