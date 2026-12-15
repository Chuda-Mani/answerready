"""Tests for the structured data (schema) check."""

import json
from pathlib import Path

from app.checks.schema import StructuredDataReport, check_structured_data

FIXTURES = Path(__file__).parent / "fixtures"
URL = "https://site.example/"


def check_fixture(name: str):
    return check_structured_data((FIXTURES / name).read_text(encoding="utf-8"), URL)


def check_json_ld(*blocks) -> StructuredDataReport:
    """Build a page from JSON-LD blocks (dicts, lists or raw strings) and check it."""
    scripts = "".join(
        f'<script type="application/ld+json">{b if isinstance(b, str) else json.dumps(b)}</script>'
        for b in blocks
    )
    return check_structured_data(f"<html><head>{scripts}</head><body></body></html>", URL)


# ---------- the saved sample pages ----------


def test_dental_clinic_has_complete_business_details_but_no_faq():
    report = check_fixture("dental_clinic.html")
    assert report.types == ["Dentist"]
    assert report.has_faq is False
    business = report.business
    assert business.type == "Dentist"
    assert business.name == "BrightSmile Dental Clinic"
    assert business.telephone == "+91 00000 00000"
    assert business.address == "12 MG Road, Vijayawada"
    assert business.opening_hours == "Mo-Sa 09:00-19:00"
    assert business.missing_fields == []


def test_graph_with_faq_organization_and_a_broken_block():
    report = check_fixture("faq_and_org.html")
    assert report.types == ["WebSite", "Organization", "AccountingService", "FAQPage"]
    assert report.broken_json_ld_blocks == 1  # the BreadcrumbList with a trailing comma

    # FAQ: HTML removed from answers; the unanswered question is skipped.
    assert [(f.question, f.answer) for f in report.faq] == [
        ("How much does GST filing cost?", "GST filing starts at ₹1,500 a month."),
        ("Do you work with startups?", "Yes, about half of our clients are startups."),
    ]

    business = report.business
    assert business.type == "AccountingService"  # the more specific of its two types
    assert business.address == "4 Banjara Hills Road, Hyderabad, 500034, IN"
    assert business.missing_fields == ["opening_hours"]


def test_microdata_business_is_found():
    report = check_fixture("microdata_business.html")
    business = report.business
    assert business.type == "HairSalon"
    assert business.name == "Lotus Hair Studio"
    assert business.telephone == "+91 00000 22222"
    assert business.address == "7 Park Street, Kolkata"
    assert business.opening_hours == "Tu-Su 10:00-20:00"
    assert business.url == "https://lotus-hair.example/"
    assert business.missing_fields == []


def test_page_without_schema():
    report = check_fixture("cafe_no_faq.html")
    assert report.types == []
    assert report.has_faq is False
    assert report.has_business is False
    assert report.broken_json_ld_blocks == 0


# ---------- tricky but common cases ----------


def test_full_schema_org_type_names_are_shortened():
    report = check_json_ld({"@type": "https://schema.org/Restaurant", "name": "Spice Route"})
    assert report.types == ["Restaurant"]
    assert report.business.type == "Restaurant"


def test_top_level_list_of_items():
    report = check_json_ld([{"@type": "WebSite"}, {"@type": "LocalBusiness", "name": "Shop"}])
    assert report.types == ["WebSite", "LocalBusiness"]
    assert report.business.name == "Shop"


def test_business_nested_inside_another_item_is_found():
    report = check_json_ld(
        {"@type": "WebSite", "publisher": {"@type": "Organization", "name": "Acme"}}
    )
    assert report.types == ["WebSite"]  # only top-level types are listed
    assert report.business.name == "Acme"


def test_faq_nested_inside_a_web_page_is_found():
    report = check_json_ld(
        {
            "@type": "WebPage",
            "mainEntity": {
                "@type": "FAQPage",
                "mainEntity": {
                    "@type": "Question",
                    "name": "Open on Sunday?",
                    "acceptedAnswer": [{"@type": "Answer", "text": "Yes, 10 to 4."}],
                },
            },
        }
    )
    assert [(f.question, f.answer) for f in report.faq] == [("Open on Sunday?", "Yes, 10 to 4.")]


def test_faq_page_with_no_answered_questions_does_not_count():
    report = check_json_ld({"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": "?"}]})
    assert report.types == ["FAQPage"]
    assert report.has_faq is False


def test_most_complete_business_is_chosen():
    report = check_json_ld(
        {"@type": "Organization", "name": "Acme"},
        {"@type": "LocalBusiness", "name": "Acme", "telephone": "123", "url": URL},
    )
    assert report.business.type == "LocalBusiness"
    assert report.business.missing_fields == ["address", "opening_hours"]


def test_online_business_does_not_need_address_or_hours():
    report = check_json_ld({"@type": "Organization", "name": "Acme", "telephone": "1", "url": URL})
    assert report.business.is_local is False
    assert report.business.missing_fields == []
    assert report.business.completeness == 1.0


def test_local_business_needs_address_and_hours():
    report = check_json_ld({"@type": "Dentist", "name": "Smile", "telephone": "1", "url": URL})
    assert report.business.is_local is True
    assert report.business.missing_fields == ["address", "opening_hours"]


def test_opening_hours_specification_counts_as_hours():
    report = check_json_ld(
        {
            "@type": "LocalBusiness",
            "openingHoursSpecification": [{"@type": "OpeningHoursSpecification", "opens": "09:00"}],
        }
    )
    assert report.business.opening_hours == "listed (openingHoursSpecification)"


def test_broken_and_empty_blocks_never_crash():
    report = check_json_ld("{not json", "", "   ", '"just a string"', {"@type": "Organization"})
    assert report.broken_json_ld_blocks == 1
    assert report.business.type == "Organization"
    assert check_structured_data("", URL).types == []


# ---------- items linked by "@id" (v3.3) ----------


def test_faq_questions_linked_by_id_are_followed():
    # Yoast, Rank Math and Stripe write FAQs this way: the FAQPage only points to its questions.
    graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": ["WebPage", "FAQPage"],
                "@id": "https://a.example/#webpage",
                "mainEntity": [{"@id": "#q1"}, {"@id": "#q2"}, {"@id": "#missing"}],
            },
            {
                "@type": "Question",
                "@id": "#q1",
                "name": "Do you deliver?",
                "acceptedAnswer": {"@id": "#a1"},
            },
            {"@type": "Answer", "@id": "#a1", "text": "Yes, across Pune."},
            {
                "@type": "Question",
                "@id": "#q2",
                "name": "Are you open on Sundays?",
                "acceptedAnswer": {"@type": "Answer", "text": "Yes, 10 to 4."},
            },
        ],
    }
    report = check_json_ld(graph)
    assert [(f.question, f.answer) for f in report.faq] == [
        ("Do you deliver?", "Yes, across Pune."),
        ("Are you open on Sundays?", "Yes, 10 to 4."),
    ]


def test_profile_page_person_linked_by_id():
    graph = {
        "@graph": [
            {"@type": "ProfilePage", "mainEntity": {"@id": "#me"}},
            {"@type": "Person", "@id": "#me", "name": "Priya Sharma", "jobTitle": "Designer"},
        ]
    }
    assert check_json_ld(graph).person.name == "Priya Sharma"


def test_business_email_and_contact_point_are_read():
    report = check_json_ld(
        {
            "@type": "Organization",
            "name": "Acme",
            "email": "mailto:hi@acme.example",
            "contactPoint": {"@type": "ContactPoint", "contactType": "support"},
        }
    )
    assert report.business.email == "hi@acme.example"
    assert report.business.contact_point is True
    assert report.business.missing_fields == ["url"]
