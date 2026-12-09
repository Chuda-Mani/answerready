"""Tests for the page reader, using saved sample pages in tests/fixtures/."""

from pathlib import Path

from app.parser import Heading, parse_html

FIXTURES = Path(__file__).parent / "fixtures"
DENTAL_URL = "https://brightsmile-dental.example/"
CAFE_URL = "https://sunrise-cafe.example/"


def load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def dental():
    return parse_html(load("dental_clinic.html"), DENTAL_URL)


def cafe():
    return parse_html(load("cafe_no_faq.html"), CAFE_URL)


# ---------- title, meta tags, language ----------


def test_title_is_read_and_tidied():
    assert dental().title == "BrightSmile Dental Clinic | Dentist in Vijayawada"
    assert cafe().title == "Home"


def test_meta_description():
    assert dental().meta_description.startswith("BrightSmile Dental is a family dental clinic")
    assert cafe().meta_description == ""


def test_meta_robots_is_lowercased_and_name_matched_any_case():
    assert dental().meta_robots == "index, follow"  # written as name="Robots", "INDEX, FOLLOW"
    assert cafe().meta_robots == "noindex"


def test_language():
    assert dental().lang == "en"
    assert cafe().lang == ""


# ---------- headings ----------


def test_headings_in_order_with_levels():
    assert dental().headings == [
        Heading(1, "BrightSmile Dental Clinic in Vijayawada"),
        Heading(2, "Frequently asked questions"),
        Heading(3, "Do you accept walk-ins?"),
        Heading(3, "Do you treat children?"),
    ]


def test_empty_headings_are_skipped():
    assert cafe().headings == [Heading(1, "Welcome"), Heading(2, "Visit us")]


# ---------- visible text ----------


def test_text_keeps_main_content():
    text = dental().text
    assert "We are open Monday to Saturday, 9 AM to 7 PM." in text
    assert "Do you treat children?" in text


def test_text_leaves_out_scripts_styles_menus_and_footer():
    text = dental().text
    assert "tracking code" not in text  # <script>
    assert "font-family" not in text  # <style>
    assert "@context" not in text  # JSON-LD inside <script>
    assert "Book an appointment" not in text  # <nav>
    assert "All rights reserved" not in text  # <footer>


def test_text_has_no_runs_of_whitespace():
    text = dental().text
    assert "  " not in text
    assert "\n" not in text


def test_word_count():
    page = parse_html("<p>One two  three\nfour.</p>", DENTAL_URL)
    assert page.word_count == 4


# ---------- text blocks (headings and paragraphs, in order) ----------


def test_blocks_in_reading_order():
    blocks = dental().blocks
    assert blocks[:3] == [
        "BrightSmile Dental Clinic in Vijayawada",
        "BrightSmile Dental is a family dental clinic in Vijayawada. We are open Monday to "
        "Saturday, 9 AM to 7 PM. Teeth cleaning starts at ₹800.",
        "Frequently asked questions",
    ]
    assert not any("All rights reserved" in b for b in blocks)  # footer left out


def test_block_inside_block_is_counted_once():
    page = parse_html("<ul><li><p>Cleaning</p></li><li>Braces</li></ul>", DENTAL_URL)
    assert page.blocks == ["Cleaning", "Braces"]


def test_text_without_block_tags_becomes_one_block():
    page = parse_html("<div>Just a <b>div</b> of text</div>", DENTAL_URL)
    assert page.blocks == ["Just a div of text"]


# ---------- internal links ----------


def test_internal_links_dental():
    assert dental().internal_links == [
        "https://brightsmile-dental.example/services",  # "#braces" version counted once
        "https://brightsmile-dental.example/book",
        "https://www.brightsmile-dental.example/contact",  # www. is the same site
        "https://brightsmile-dental.example/privacy",  # footer links are still found
    ]
    # Left out: the page itself, the PDF, tel:, mailto: and the WHO website.


def test_internal_links_cafe():
    assert cafe().internal_links == [
        "https://sunrise-cafe.example/menu",
        "https://sunrise-cafe.example/menu/",
        "https://sunrise-cafe.example/gallery",
        "http://sunrise-cafe.example/contact",
    ]
    # Left out: the image, javascript:, "#top" and Instagram.


# ---------- messy or empty pages never crash ----------


def test_almost_empty_page():
    page = parse_html(load("minimal.html"), "https://soon.example/")
    assert page.title == ""
    assert page.headings == []
    assert page.text == "Coming soon."
    assert page.internal_links == []


def test_empty_and_broken_html():
    assert parse_html("", DENTAL_URL).text == ""
    broken = parse_html("<title>Hi</title><h1>Unclosed <p>tags <a href='/x'>x", DENTAL_URL)
    assert broken.title == "Hi"
    assert broken.headings[0].level == 1
    assert broken.internal_links == ["https://brightsmile-dental.example/x"]


def test_faq_questions_from_accordions_and_faq_lists():
    html = (
        "<html><body>"
        "<details><summary> Do you   deliver? </summary><p>Yes.</p></details>"
        "<details><summary>Read more</summary><p>Not a question.</p></details>"
        "<dl><dt>Are you open on Sundays?</dt><dd>No.</dd><dt>Price</dt><dd>₹99</dd></dl>"
        "<nav><details><summary>Menu question?</summary></details></nav>"
        "</body></html>"
    )
    page = parse_html(html, "https://site.example/")
    # Tidied, only questions, and never from menus.
    assert page.faq_questions == ["Do you deliver?", "Are you open on Sundays?"]
