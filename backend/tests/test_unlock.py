"""Tests for step 5c: fixes stay locked until an email unlocks them (email kept as a lead)."""

import pytest
from fastapi.testclient import TestClient
from test_db import FakeSupabase

from app.jobs import JobStore
from app.leads import CONSENT_TEXT, BadEmail, clean_email
from app.main import app, get_audit_runner, get_job_store

FAQ_CODE = '<script type="application/ld+json">\n{"@type": "FAQPage"}\n</script>'


async def runner_with_fixes(url, on_progress):
    for key in ["crawlers", "pages", "schema", "score", "questions", "fixes"]:
        on_progress(key)
    return {
        "status": "done",
        "url": url,
        "score": 45,
        "issues": [{"id": "faq", "severity": "critical", "title": "No FAQ", "points": 17}],
        "fixes": [
            {
                "id": "faq_schema",
                "issue_ids": ["faq"],
                "title": "Add FAQ schema",
                "where": "Paste inside <head>.",
                "code": FAQ_CODE,
                "written_by": "code",
                "placeholders": ["[your phone number]"],
            }
        ],
    }


async def runner_without_fixes(url, on_progress):
    return {"status": "done", "url": url, "score": 100, "issues": [], "fixes": []}


@pytest.fixture
def supabase():
    return FakeSupabase()


@pytest.fixture(autouse=True)
def reset_overrides():
    yield
    app.dependency_overrides.clear()


def client_with(store, runner=runner_with_fixes) -> TestClient:
    app.dependency_overrides[get_audit_runner] = lambda: runner
    app.dependency_overrides[get_job_store] = lambda: store
    return TestClient(app)


def start(client) -> str:
    return client.post("/api/audits", json={"url": "dental.example"}).json()["id"]


GOOD = {"email": "Owner@DentalClinic.in", "consent": True}


# ---------- locked until unlocked ----------


def test_a_finished_report_comes_without_fix_code():
    client = client_with(JobStore())
    job = client.get(f"/api/audits/{start(client)}").json()

    assert job["fixes_locked"] is True
    assert job["consent_text"] == CONSENT_TEXT
    fix = job["result"]["fixes"][0]
    assert fix["code"] == "" and fix["placeholders"] == []
    assert fix["title"] == "Add FAQ schema" and fix["where"] == "Paste inside <head>."
    assert fix["lines"] == 3  # so the page can draw a placeholder of the right size
    assert "FAQPage" not in str(job)  # the code is not hidden: it is not sent at all
    assert job["result"]["score"] == 45  # everything else is still free


def test_the_database_keeps_the_full_report(supabase):
    client = client_with(JobStore(db=supabase.db()))
    job_id = start(client)
    assert supabase.rows[job_id]["report"]["fixes"][0]["code"] == FAQ_CODE


def test_unlock_returns_the_fixes_and_keeps_the_lead(supabase):
    client = client_with(JobStore(db=supabase.db()))
    job_id = start(client)

    response = client.post(f"/api/audits/{job_id}/unlock", json=GOOD)
    assert response.status_code == 200
    job = response.json()
    assert job["fixes_locked"] is False and "consent_text" not in job
    assert job["result"]["fixes"][0]["code"] == FAQ_CODE

    assert supabase.leads == [
        {
            "email": "Owner@dentalclinic.in",  # domain tidied to lower case
            "audit_id": job_id,
            "site_url": "https://dental.example",
            "consent": CONSENT_TEXT,
        }
    ]
    assert supabase.rows[job_id]["unlocked_at"]


def test_an_unlocked_report_stays_unlocked_after_a_restart(supabase):
    client = client_with(JobStore(db=supabase.db()))
    job_id = start(client)
    client.post(f"/api/audits/{job_id}/unlock", json=GOOD)

    restarted = client_with(JobStore(db=supabase.db()))
    job = restarted.get(f"/api/audits/{job_id}").json()
    assert job["fixes_locked"] is False
    assert job["result"]["fixes"][0]["code"] == FAQ_CODE


def test_a_second_email_is_kept_too(supabase):
    client = client_with(JobStore(db=supabase.db()))
    job_id = start(client)
    client.post(f"/api/audits/{job_id}/unlock", json=GOOD)
    client.post(f"/api/audits/{job_id}/unlock", json={**GOOD, "email": "partner@clinic.in"})
    assert [lead["email"] for lead in supabase.leads] == [
        "Owner@dentalclinic.in",
        "partner@clinic.in",
    ]


# ---------- refused unlocks ----------


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ({"email": "owner@dentalclinic.in", "consent": False}, "tick the box"),
        ({"email": "not-an-email", "consent": True}, "valid email"),
        ({"email": "a@b", "consent": True}, "valid email"),
        ({"email": "owner..x@clinic.in", "consent": True}, "valid email"),
        ({"email": "someone@mailinator.com", "consent": True}, "really use"),
        ({"email": "you@example.com", "consent": True}, "really use"),
    ],
)
def test_bad_unlocks_are_refused_and_nothing_is_kept(supabase, body, message):
    client = client_with(JobStore(db=supabase.db()))
    job_id = start(client)
    response = client.post(f"/api/audits/{job_id}/unlock", json=body)
    assert response.status_code == 400
    assert message in response.json()["detail"]
    assert supabase.leads == []
    assert client.get(f"/api/audits/{job_id}").json()["fixes_locked"] is True


def test_missing_email_is_a_validation_error():
    client = client_with(JobStore())
    response = client.post(f"/api/audits/{start(client)}/unlock", json={"consent": True})
    assert response.status_code == 422


def test_unknown_report_cannot_be_unlocked(supabase):
    client = client_with(JobStore(db=supabase.db()))
    assert client.post(f"/api/audits/{'e' * 32}/unlock", json=GOOD).status_code == 404
    assert client.post("/api/audits/nonsense/unlock", json=GOOD).status_code == 404
    assert supabase.leads == []


def test_a_report_without_fixes_has_nothing_to_unlock():
    client = client_with(JobStore(), runner=runner_without_fixes)
    job_id = start(client)
    assert client.get(f"/api/audits/{job_id}").json()["fixes_locked"] is False
    response = client.post(f"/api/audits/{job_id}/unlock", json=GOOD)
    assert response.status_code == 409


# ---------- when the database has trouble ----------


def test_visitor_still_gets_the_fixes_if_the_lead_cannot_be_saved(supabase, caplog):
    supabase.leads_down = True
    client = client_with(JobStore(db=supabase.db()))
    response = client.post(f"/api/audits/{start(client)}/unlock", json=GOOD)
    assert response.status_code == 200
    assert response.json()["result"]["fixes"][0]["code"] == FAQ_CODE
    assert "Could not save the email" in caplog.text
    assert "dentalclinic" not in caplog.text.lower()  # emails never go into the logs


def test_unlock_works_without_a_database():
    client = client_with(JobStore())
    response = client.post(f"/api/audits/{start(client)}/unlock", json=GOOD)
    assert response.status_code == 200 and response.json()["fixes_locked"] is False


# ---------- the email check itself ----------


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("  owner@clinic.in ", "owner@clinic.in"),
        ("Priya.Sharma+aeo@Gmail.COM", "Priya.Sharma+aeo@gmail.com"),
        ("o'brien@shop.co.uk", "o'brien@shop.co.uk"),
        ("info@my-dental-clinic.com", "info@my-dental-clinic.com"),
    ],
)
def test_real_emails_are_accepted(raw, clean):
    assert clean_email(raw) == clean


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "plainaddress",
        "@clinic.in",
        "owner@",
        "owner@clinic",
        "owner@-clinic.in",
        ".owner@clinic.in",
        "owner.@clinic.in",
        "own er@clinic.in",
        "owner@clinic.in<script>",
        "a" * 65 + "@clinic.in",
        "owner@" + "a" * 250 + ".in",
    ],
)
def test_broken_emails_are_refused(raw):
    with pytest.raises(BadEmail):
        clean_email(raw)
