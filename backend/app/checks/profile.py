"""Site type and profile check: is this a business, or a person's own site (a portfolio)?

The score asks different questions of different sites. A dental clinic should show its
address and opening hours; a developer's portfolio should say who the person is, link to
their professional profiles and offer a way to contact them. Judging a portfolio by
business rules gives an unfair score.

The type is decided by plain rules (no AI), so the same site always gets the same type:
- Business schema on the site (Organization, LocalBusiness, Dentist...) -> business.
- A Person profile schema (and no business schema) -> personal.
- Otherwise personal only if at least two of these show on the homepage:
    * it introduces someone in first person ("Hi, I'm ...", "I am ...", "My name is ...")
    * the title or main heading uses personal-site words (portfolio, resume, developer...)
    * it links to a personal LinkedIn profile (linkedin.com/in/...) or a GitHub profile
- Anything else -> business (the rules most sites are built for).

Visitors can ask for a check under the other type if this guess is wrong.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from app.checks.schema import StructuredDataReport
from app.parser import ParsedPage

BUSINESS = "business"
PERSONAL = "personal"
SITE_TYPES = (BUSINESS, PERSONAL)
SITE_TYPE_LABELS = {BUSINESS: "Business site", PERSONAL: "Personal site / portfolio"}

FIRST_PERSON = re.compile(
    r"\b(?:hi|hello|hey)\b[\s,!.]*(?:there[\s,!.]*)?i(?:'|’)?m\b"
    r"|\bi am\b|\bi(?:'|’)m\b|\bmy name is\b",
    re.IGNORECASE,
)
INTRO_WORDS = 120  # first-person intro must come in the first ~120 words of the homepage
PERSONAL_WORDS = re.compile(
    r"\b(portfolio|resume|résumé|cv|developer|engineer|designer|intern|freelancer|freelance"
    r"|student|photographer|writer|artist|researcher|personal website|about me)\b",
    re.IGNORECASE,
)

# Professional profile sites, by host. A link to one of these is a "profile link".
PROFILE_SITES = {
    "linkedin.com": "LinkedIn",
    "github.com": "GitHub",
    "gitlab.com": "GitLab",
    "x.com": "X",
    "twitter.com": "X",
    "behance.net": "Behance",
    "dribbble.com": "Dribbble",
    "medium.com": "Medium",
    "kaggle.com": "Kaggle",
    "huggingface.co": "Hugging Face",
    "stackoverflow.com": "Stack Overflow",
    "dev.to": "DEV",
    "scholar.google.com": "Google Scholar",
    "orcid.org": "ORCID",
    "youtube.com": "YouTube",
}

# The sections a personal site is expected to have, and words that name them.
SECTIONS = {
    "about": ("about", "bio", "who i am", "introduction"),
    "work": ("projects", "project", "work", "portfolio", "case studies", "case study", "writing"),
    "experience": ("experience", "work history", "resume", "résumé", "cv", "career", "education"),
    "skills": ("skills", "tech stack", "stack", "tools", "expertise", "services"),
    "contact": ("contact", "get in touch", "hire me", "let's talk", "let’s talk", "email me"),
}
SECTION_NAMES = {
    "about": "About",
    "work": "Projects or work",
    "experience": "Experience",
    "skills": "Skills",
    "contact": "Contact",
}


@dataclass
class SiteType:
    kind: str  # "business" or "personal"
    reasons: list[str] = field(default_factory=list)  # plain-English, shown on the report

    @property
    def label(self) -> str:
        return SITE_TYPE_LABELS[self.kind]


@dataclass
class ProfileReport:
    profile_links: list[str] = field(default_factory=list)  # e.g. ["LinkedIn", "GitHub"]
    profile_urls: list[str] = field(default_factory=list)
    has_contact: bool = False
    sections_found: list[str] = field(default_factory=list)  # keys of SECTIONS

    @property
    def sections_missing(self) -> list[str]:
        return [key for key in SECTIONS if key not in self.sections_found]


# ---------- the site type ----------


def detect_site_type(pages: list[ParsedPage], schemas: list[StructuredDataReport]) -> SiteType:
    if any(s.business for s in schemas):
        return SiteType(BUSINESS, ["Your site has business details in its structured data."])
    if any(s.person for s in schemas):
        return SiteType(PERSONAL, ["Your site has a Person profile in its structured data."])
    if not pages:
        return SiteType(BUSINESS)

    home = pages[0]
    reasons = []
    intro = " ".join(" ".join(home.blocks).split()[:INTRO_WORDS])
    if FIRST_PERSON.search(intro):
        reasons.append("your homepage introduces you in first person")
    h1 = next((h.text for h in home.headings if h.level == 1), "")
    word = PERSONAL_WORDS.search(f"{home.title} {h1}")
    if word:
        reasons.append(f'your title or main heading says "{word.group(0)}"')
    personal_links = [
        u for u in home.external_links if _is_personal_linkedin(u) or _host(u) == "github.com"
    ]
    if personal_links:
        reasons.append(
            "it links to your " + _join(sorted({_profile_site(u) for u in personal_links}))
        )
    if len(reasons) >= 2:
        return SiteType(PERSONAL, [_sentence(reasons)])
    return SiteType(BUSINESS)


# ---------- profile details (used for personal sites) ----------


def check_profile(pages: list[ParsedPage]) -> ProfileReport:
    report = ProfileReport()
    if not pages:
        return report
    for url in pages[0].external_links:
        site = _profile_site(url)
        if site and site not in report.profile_links:
            report.profile_links.append(site)
            report.profile_urls.append(url)

    labels = [label.lower() for page in pages for label in page.link_labels]
    headings = [h.text.lower() for page in pages for h in page.headings]
    paths = [urlsplit(u).path.lower() for page in pages for u in page.internal_links]
    names = labels + headings
    for key, words in SECTIONS.items():
        if any(_has_word(name, words) for name in names) or any(
            f"/{w}" in path for path in paths for w in words if " " not in w
        ):
            report.sections_found.append(key)

    report.has_contact = (
        any(page.has_email_link for page in pages) or "contact" in report.sections_found
    )
    return report


# ---------- helpers ----------


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")


def _profile_site(url: str) -> str:
    host = _host(url)
    for domain, name in PROFILE_SITES.items():
        if host == domain or host.endswith("." + domain):
            return name
    return ""


def _is_personal_linkedin(url: str) -> bool:
    return _host(url).endswith("linkedin.com") and urlsplit(url).path.lower().startswith("/in/")


def _has_word(text: str, words: tuple[str, ...]) -> bool:
    return any(re.search(rf"(?<![a-z]){re.escape(w)}(?![a-z])", text) for w in words)


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _sentence(reasons: list[str]) -> str:
    text = _join(reasons)
    return text[0].upper() + text[1:] + "."
