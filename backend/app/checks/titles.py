"""Title check: do page titles say what the page is about?

The <title> is the text in the browser tab and the headline in search results.
AI tools and search engines use it to decide what a page answers.

    Bad:  "Home", "Services", "Welcome"
    Good: "BrightSmile Dental | Dentist in Vijayawada"

Problems we flag per page:
- missing    no title at all
- generic    a title like "Home" or "Contact Us" that says nothing about the business
- too_short  fewer than 3 words
- too_long   over 65 characters (search results cut it off). Half a problem: AI tools
             still read the whole title, so such a page keeps half its credit.
- duplicate  the same title on more than one page
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from app.parser import ParsedPage

MIN_WORDS = 3
MAX_CHARS = 65

GENERIC_TITLES = {
    "home", "homepage", "home page", "welcome", "untitled", "untitled document",
    "index", "default", "page", "new page", "my site", "my website", "website",
    "services", "our services", "about", "about us", "contact", "contact us",
    "blog", "news", "products", "shop", "gallery", "faq", "faqs",
}  # fmt: skip


@dataclass
class PageTitle:
    url: str
    title: str
    problems: list[str] = field(default_factory=list)

    @property
    def is_good(self) -> bool:
        return not self.problems

    @property
    def credit(self) -> float:
        """1 for a good title, 0.5 if its only problem is length, else 0."""
        if not self.problems:
            return 1.0
        return 0.5 if self.problems == ["too_long"] else 0.0


@dataclass
class TitleReport:
    pages: list[PageTitle]

    @property
    def good_count(self) -> int:
        return sum(p.is_good for p in self.pages)

    @property
    def credit(self) -> float:
        """Sum of the pages' credits (a too-long title counts half)."""
        return sum(p.credit for p in self.pages)

    @property
    def share_good(self) -> float:
        """Fraction of pages with a good title: 0.0 to 1.0."""
        return self.good_count / len(self.pages) if self.pages else 0.0


def title_problems(title: str) -> list[str]:
    """Problems with one title on its own (duplicates need all pages, see check_titles)."""
    if not title:
        return ["missing"]
    simple = re.sub(r"[^a-z0-9 ]+", " ", title.lower())
    simple = re.sub(r"\s+", " ", simple).strip()
    problems = []
    if simple in GENERIC_TITLES:
        problems.append("generic")
    elif len(title.split()) < MIN_WORDS:
        problems.append("too_short")
    if len(title) > MAX_CHARS:
        problems.append("too_long")
    return problems


def check_titles(pages: list[ParsedPage]) -> TitleReport:
    counts = Counter(p.title.lower() for p in pages if p.title)
    results = []
    for page in pages:
        problems = title_problems(page.title)
        if page.title and counts[page.title.lower()] > 1:
            problems.append("duplicate")
        results.append(PageTitle(page.url, page.title, problems))
    return TitleReport(results)
