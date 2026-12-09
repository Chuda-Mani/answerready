"""Gender-neutral wording for AI-written text about a person.

A name doesn't tell anyone a person's pronouns, so AI text in our reports refers to people by
name or as "they". The prompts ask for this, but models still slip ("Is he available for
work?"), so code enforces it: gendered pronouns are rewritten to the neutral form.

    "Is he available for freelance work?"  ->  "Are they available for freelance work?"
    "What is his current role?"            ->  "What is their current role?"
    "How can I contact her?"               ->  "How can I contact them?"

Quotes copied from the website (evidence) are never changed: they must match the site.
"""

from __future__ import annotations

import re

# Phrases first, so the verb agrees with "they": "is he" -> "are they", "he has" -> "they have".
_PHRASES = [
    (
        r"\b(?:is|was) (?:he|she)\b",
        lambda m: "were they" if m.group(0)[:3].lower() == "was" else "are they",
    ),
    (r"\b(?:he|she) is\b", "they are"),
    (r"\b(?:he|she) was\b", "they were"),
    (r"\bhas (?:he|she)\b", "have they"),
    (r"\b(?:he|she) has\b", "they have"),
    (r"\bdoes (?:he|she)\b", "do they"),
    (r"\b(?:he|she) does\b", "they do"),
    (r"\b(?:he|she)(?:'|’)s\b", "they're"),
    (r"\b(?:himself|herself)\b", "themself"),
    (r"\bhers\b", "theirs"),
    (r"\bhis\b", "their"),
    (r"\bhim\b", "them"),
]
# "her" is "them" after these words ("contact her"), otherwise "their" ("her skills").
_OBJECT_BEFORE = (
    "contact|hire|reach|email|call|ask|meet|book|about|with|for|to|from|by|of|at|follow|message"
)


def _keep_case(original: str, replacement: str) -> str:
    return replacement[:1].upper() + replacement[1:] if original[:1].isupper() else replacement


def neutral_pronouns(text: str) -> str:
    for pattern, replacement in _PHRASES:
        text = re.sub(
            pattern,
            lambda m, r=replacement: _keep_case(m.group(0), r(m) if callable(r) else r),
            text,
            flags=re.IGNORECASE,
        )
    text = re.sub(
        rf"\b({_OBJECT_BEFORE}) her\b",
        lambda m: f"{m.group(1)} them",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"\bher\b", lambda m: _keep_case(m.group(0), "their"), text, flags=re.IGNORECASE)
    return re.sub(
        r"\b(?:he|she)\b", lambda m: _keep_case(m.group(0), "they"), text, flags=re.IGNORECASE
    )
