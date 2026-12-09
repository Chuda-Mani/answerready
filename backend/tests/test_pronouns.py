"""Tests for gender-neutral wording in AI-written text."""

import pytest

from app.ai.pronouns import neutral_pronouns
from app.ai.questions import validate_questions


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("What is his current role?", "What is their current role?"),
        (
            "Is he available for freelance or full-time work?",
            "Are they available for freelance or full-time work?",
        ),
        ("Where has he worked previously?", "Where have they worked previously?"),
        ("What has she built?", "What have they built?"),
        ("Does she take on remote projects?", "Do they take on remote projects?"),
        ("How can I contact her?", "How can I contact them?"),
        ("What are her main skills?", "What are their main skills?"),
        ("He is a designer and she was a nurse.", "They are a designer and they were a nurse."),
        ("Was she trained in Pune?", "Were they trained in Pune?"),
        ("Who is Priya Sharma?", "Who is Priya Sharma?"),  # names stay
        ("The shelf has the theme the heater needs.", "The shelf has the theme the heater needs."),
    ],
)
def test_gendered_pronouns_become_neutral(before, after):
    assert neutral_pronouns(before) == after


def test_ai_questions_are_made_neutral_but_quotes_from_the_site_are_not():
    site = "Chuda Mani Kakarla is an AI Intern. He builds RAG agents in Python."
    data = {
        "business_type": "AI Intern",
        "questions": [
            {"question": "Is he available for work?", "status": "not_answered"},
            {
                "question": "What does he build?",
                "status": "answered",
                "evidence": "He builds RAG agents in Python",
            },
            {
                "question": "What is his role?",
                "status": "answered",
                "evidence": "Chuda Mani Kakarla is an AI Intern",
            },
        ],
    }
    result = validate_questions(data, site)
    assert [q.question for q in result.questions] == [
        "Are they available for work?",
        "What do they build?",
        "What is their role?",
    ]
    assert result.questions[1].evidence == "He builds RAG agents in Python"  # the site's own words
