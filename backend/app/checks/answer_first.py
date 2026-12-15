"""Answer-first check: how quickly does the page say what the business is and does?

AI tools like to quote a short, clear statement near the top of a page, such as
"BrightSmile Dental is a family dental clinic in Vijayawada." If a visitor has to
read a long story first, AI tools are less likely to find and quote the answer.

We read the page's headings and paragraphs in order, split them into sentences,
and find the first "direct answer" sentence: a statement (not a question) of a
sensible length that describes what someone is or does ("X is a ...", "we offer ...").
The result is how many words come before it. Plain rules, no AI, so it's repeatable.

The sentence must be about *this business*: the business's name must come before the
"is a / offers" part ("BrightSmile Dental is a ..."), or the sentence starts with
"We" / "Our". The name comes from the business schema, the page title and the domain
(see name_keys). Without this, "Lists are one of Python's data types" on python.org
would wrongly count as the site's answer.

On personal sites (portfolios), a first-person introduction also counts:
"Hi, I'm Priya Sharma, a UX designer in Pune." or "I build data pipelines for startups."

Second chance: if the page text has no early answer, we read the homepage's meta
description (the summary search results show under the title). Search engines and AI
search tools see it, so an answer there earns half points (see app/scoring.py). The page
text still matters more: most AI answers quote what's written on the page itself.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import urlsplit

from app.parser import ParsedPage

# Words that never identify a business on their own.
NOT_A_NAME = {
    "the", "and", "for", "welcome", "home", "homepage", "official", "site", "website",
    "web", "www", "best", "top", "our", "your", "page", "online", "com", "net", "org",
}  # fmt: skip

GOOD_MAX_WORDS_BEFORE = 60  # an answer within the first ~60 words counts as answer-first
MIN_ANSWER_WORDS = 5
MAX_ANSWER_WORDS = 50

# Everyday verbs for "what a business does": "Acme Plumbing fixes leaks", "Answer Ready
# makes sure ...". Only counts when the business name comes first (is_about_business), so
# a random sentence using one of these words isn't mistaken for the site's answer.
DOES_VERBS = {
    "offers", "provides", "specialises", "specializes", "serves", "helps", "sells",
    "delivers", "makes", "builds", "creates", "designs", "develops", "gives", "gets",
    "turns", "runs", "repairs", "fixes", "installs", "teaches", "trains", "connects",
    "manages", "handles", "supports", "brings", "lets", "protects", "tracks", "measures",
    "ensures", "cleans", "cooks", "bakes", "treats", "cares", "plans", "organises",
    "organizes", "writes", "produces", "supplies", "rents", "hosts", "finds", "checks",
}  # fmt: skip
# Phrases that usually mean "this sentence says what the business is or does".
DIRECT_ANSWER = re.compile(
    r"\b(is|are) (a|an|the|one of)\b"
    r"|\b(we|our team|our clinic|our company) (offer|provide|help|specialise|specialize"
    r"|make|sell|serve|build|design|deliver|are)\b"
    r"|\b(" + "|".join(sorted(DOES_VERBS)) + r")\b",
    re.IGNORECASE,
)
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
# Personal sites: "I'm ...", "Hi, I'm ...", "I am ...", "My name is ...", "I build/design ...".
FIRST_PERSON_ANSWER = re.compile(
    r"^(?:(?:hi|hello|hey)\b[\s,!.]*(?:there[\s,!.]*)?)?"
    r"(?:i(?:'|’)m\b|i am\b|my name is\b"
    r"|i (?:build|design|develop|create|write|help|make|teach|work|research|study|lead|run)\b)",
    re.IGNORECASE,
)


@dataclass
class AnswerFirstReport:
    words_before_answer: int | None  # None = no direct answer sentence found at all
    answer_sentence: str = ""
    description_sentence: str = ""  # the answer found in the meta description, if used

    @property
    def is_answer_first(self) -> bool:
        return (
            self.words_before_answer is not None
            and self.words_before_answer <= GOOD_MAX_WORDS_BEFORE
        )


def is_direct_answer(sentence: str, first_person: bool = False) -> bool:
    words = len(sentence.split())
    if not (MIN_ANSWER_WORDS <= words <= MAX_ANSWER_WORDS) or sentence.rstrip().endswith("?"):
        return False
    if first_person and FIRST_PERSON_ANSWER.match(sentence.strip()):
        return True
    return DIRECT_ANSWER.search(sentence) is not None


def _plain(text: str) -> str:
    """Lowercase without accents: 'Sunrise Café' -> 'sunrise cafe'."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).lower()


def _first_name_word(text: str) -> str | None:
    words = re.findall(r"[a-z0-9]+", _plain(text))
    return next((w for w in words if len(w) >= 3 and w not in NOT_A_NAME), None)


def name_keys(page: ParsedPage, business_name: str = "") -> list[str]:
    """Words that identify the business, e.g. ['brightsmile', 'dentist'].

    Taken from the business schema name, each part of the page title
    ("BrightSmile Dental | Dentist in Vijayawada" has two parts) and the domain.
    """
    sources = [business_name, *re.split(r"\s+[|\-–—·•]\s+|:\s+", page.title)]
    host = (urlsplit(page.url).hostname or "").removeprefix("www.")
    sources.append(host.split(".")[0].replace("-", " "))
    keys: list[str] = []
    for source in sources:
        key = _first_name_word(source)
        if key and key not in keys:
            keys.append(key)
    return keys


def is_about_business(sentence: str, names: list[str]) -> bool:
    """Does the business's name come before the 'is a / offers' part (or 'We/Our ...')?"""
    if not names:  # no name known: accept any direct answer
        return True
    plain = _plain(sentence).strip()
    if re.match(r"(we|our)\b", plain):
        return True
    match = DIRECT_ANSWER.search(plain)
    if not match:
        return False
    before = plain[: match.start()]
    return any(re.search(rf"\b{re.escape(name)}\b", before) for name in names)


def check_answer_first(
    page: ParsedPage, names: list[str] | None = None, *, first_person: bool = False
) -> AnswerFirstReport:
    """Words before the first direct answer. With `names`, the answer must be about them.
    first_person=True (personal sites): "Hi, I'm ..." introductions count too."""
    words_so_far = 0
    for block in page.blocks:
        for sentence in SENTENCE_END.split(block):
            if (
                first_person
                and is_direct_answer(sentence, first_person=True)
                and (FIRST_PERSON_ANSWER.match(sentence.strip()))
            ):
                return AnswerFirstReport(words_so_far, sentence.strip())
            if is_direct_answer(sentence) and is_about_business(sentence, names or []):
                return AnswerFirstReport(words_so_far, sentence.strip())
            words_so_far += len(sentence.split())
    return AnswerFirstReport(None)


def description_answer(
    page: ParsedPage, names: list[str] | None = None, *, first_person: bool = False
) -> str:
    """The first direct answer in the homepage's meta description, or ''."""
    for sentence in SENTENCE_END.split(page.meta_description):
        sentence = sentence.strip()
        if first_person and is_direct_answer(sentence, first_person=True):
            if FIRST_PERSON_ANSWER.match(sentence):
                return sentence
        if is_direct_answer(sentence) and is_about_business(sentence, names or []):
            return sentence
    return ""
