"""Tests for the answer-first check."""

from pathlib import Path

import pytest

from app.checks.answer_first import (
    check_answer_first,
    is_about_business,
    is_direct_answer,
    name_keys,
)
from app.parser import parse_html

FIXTURES = Path(__file__).parent / "fixtures"


def page_from(name: str):
    return parse_html((FIXTURES / name).read_text(encoding="utf-8"), "https://site.example/")


def page_from_html(body: str):
    return parse_html(f"<html><body>{body}</body></html>", "https://site.example/")


# ---------- the saved sample pages ----------


def test_dental_clinic_answers_first():
    report = check_answer_first(page_from("dental_clinic.html"))
    assert report.answer_sentence == "BrightSmile Dental is a family dental clinic in Vijayawada."
    assert report.words_before_answer == 5  # only the 5-word h1 comes before it
    assert report.is_answer_first is True


def test_cafe_buries_the_answer_after_a_long_story():
    report = check_answer_first(page_from("cafe_no_faq.html"))
    assert report.answer_sentence.startswith("Sunrise Café is a bakery café in Pune")
    assert report.words_before_answer > 60
    assert report.is_answer_first is False


def test_page_with_no_direct_answer():
    report = check_answer_first(page_from("minimal.html"))  # just "Coming soon."
    assert report.words_before_answer is None
    assert report.answer_sentence == ""
    assert report.is_answer_first is False


# ---------- what counts as a direct answer ----------


@pytest.mark.parametrize(
    "sentence",
    [
        "Green Leaf Accounting is a tax firm for small businesses in Hyderabad.",
        "We offer GST filing, payroll and bookkeeping for startups.",
        "Lotus Hair Studio provides haircuts and colouring in Kolkata.",
        "Our team helps families plan affordable holidays across India.",
        "Spice Route is one of the oldest restaurants in Chennai.",
    ],
)
def test_direct_answers(sentence):
    assert is_direct_answer(sentence) is True


@pytest.mark.parametrize(
    "sentence",
    [
        "What is a root canal?",  # a question, not an answer
        "It is a.",  # too short
        "Welcome to our website!",  # says nothing about the business
        "Our story began many years ago in a small kitchen.",  # a story, not an answer
        "We " + "really " * 50 + "offer bread.",  # far too long to quote
    ],
)
def test_not_direct_answers(sentence):
    assert is_direct_answer(sentence) is False


def test_words_are_counted_across_headings_and_paragraphs():
    page = page_from_html(
        "<h1>Welcome to our home</h1>"  # 4 words
        "<p>Thanks for visiting today. We are glad.</p>"  # "We are glad." is too short
        "<p>Acme Plumbing is a 24-hour plumber in Pune.</p>"
    )
    report = check_answer_first(page)
    assert report.words_before_answer == 4 + 4 + 3
    assert report.answer_sentence == "Acme Plumbing is a 24-hour plumber in Pune."


# ---------- the answer must be about this business ----------


def test_name_keys_come_from_schema_title_and_domain():
    page = parse_html(
        "<title>BrightSmile Dental Clinic | Dentist in Vijayawada</title>",
        "https://www.brightsmile-dental.example/",
    )
    assert name_keys(page) == ["brightsmile", "dentist"]
    assert name_keys(page, "Smile Studio") == ["smile", "brightsmile", "dentist"]


def test_name_keys_skip_generic_words():
    page = parse_html("<title>Welcome to Python.org</title>", "https://www.python.org/")
    assert name_keys(page) == ["python"]


def test_sentence_about_something_else_is_not_the_answer():
    page = parse_html(
        "<title>Welcome to Python.org</title><body>"
        "<p>Lists are one of the compound data types that Python understands.</p>"
        "<p>Python is a programming language that lets you work quickly.</p></body>",
        "https://www.python.org/",
    )
    report = check_answer_first(page, name_keys(page))
    assert report.answer_sentence == "Python is a programming language that lets you work quickly."
    assert report.words_before_answer == 11  # the skipped 11-word sentence about lists


@pytest.mark.parametrize(
    ("sentence", "expected"),
    [
        ("Sunrise Café is a bakery café in Pune.", True),  # accents don't matter
        ("We offer fresh bread and cakes every day.", True),  # "we" = the business itself
        ("Our bakery is a family business since 1990.", True),
        ("Bread is a staple food that Sunrise loves.", False),  # name comes after "is a"
    ],
)
def test_is_about_business(sentence, expected):
    assert is_about_business(sentence, ["sunrise"]) is expected


def test_without_names_any_direct_answer_counts():
    assert is_about_business("Bread is a staple food in many homes.", []) is True


def test_text_without_paragraph_tags_still_works():
    page = page_from_html("<div>Acme Plumbing is a 24-hour plumber in Pune.</div>")
    assert check_answer_first(page).words_before_answer == 0


# ---------- everyday "does" verbs (scoring v3.2) ----------


@pytest.mark.parametrize(
    "sentence",
    [
        "Answer Ready makes sure the answer mentions you.",
        "Acme Plumbing fixes leaks across Pune within an hour.",
        "Sunrise Bakery bakes fresh bread every morning.",
        "Code Club teaches children to build apps.",
    ],
)
def test_everyday_verbs_after_the_name_count(sentence):
    names = ["answer", "acme", "sunrise", "code"]
    assert is_direct_answer(sentence)
    assert is_about_business(sentence, names)


def test_everyday_verb_without_the_name_first_does_not_count():
    # "makes" appears, but the sentence isn't about the business.
    assert not is_about_business("Good coffee makes every morning better.", ["sunrise"])


def test_answer_found_on_a_page_using_an_everyday_verb():
    page = page_from_html(
        "<h1>AI search SEO for small businesses</h1>"
        "<p>Answer Ready makes sure the answer mentions you.</p>"
    )
    report = check_answer_first(page, ["answer"])
    assert report.answer_sentence == "Answer Ready makes sure the answer mentions you."
    assert report.is_answer_first
