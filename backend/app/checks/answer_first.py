"""Answer-first check: how quickly does the page say what the business is and does?

AI tools like to quote a short, clear statement near the top of a page, such as
"BrightSmile Dental is a family dental clinic in Vijayawada." If a visitor has to
read a long story first, AI tools are less likely to find and quote the answer.

We read the page's headings and paragraphs in order, split them into sentences,
and find the first "direct answer" sentence: a statement (not a question) of a
sensible length that describes what someone is or does ("X is a ...", "we offer ...").
The result is how many words come before it. Plain rules, no AI, so it's repeatable.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.parser import ParsedPage

GOOD_MAX_WORDS_BEFORE = 60  # an answer within the first ~60 words counts as answer-first
MIN_ANSWER_WORDS = 5
MAX_ANSWER_WORDS = 50

# Phrases that usually mean "this sentence says what the business is or does".
DIRECT_ANSWER = re.compile(
    r"\b(is|are) (a|an|the|one of)\b"
    r"|\b(we|our team|our clinic|our company) (offer|provide|help|specialise|specialize"
    r"|make|sell|serve|build|design|deliver|are)\b"
    r"|\b(offers|provides|specialises|specializes|serves|helps|sells|delivers)\b",
    re.IGNORECASE,
)
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


@dataclass
class AnswerFirstReport:
    words_before_answer: int | None  # None = no direct answer sentence found at all
    answer_sentence: str = ""

    @property
    def is_answer_first(self) -> bool:
        return (
            self.words_before_answer is not None
            and self.words_before_answer <= GOOD_MAX_WORDS_BEFORE
        )


def is_direct_answer(sentence: str) -> bool:
    words = len(sentence.split())
    return (
        MIN_ANSWER_WORDS <= words <= MAX_ANSWER_WORDS
        and not sentence.rstrip().endswith("?")
        and DIRECT_ANSWER.search(sentence) is not None
    )


def check_answer_first(page: ParsedPage) -> AnswerFirstReport:
    words_so_far = 0
    for block in page.blocks:
        for sentence in SENTENCE_END.split(block):
            if is_direct_answer(sentence):
                return AnswerFirstReport(words_so_far, sentence.strip())
            words_so_far += len(sentence.split())
    return AnswerFirstReport(None)
