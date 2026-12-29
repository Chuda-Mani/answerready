"""Tests for step 5c: fixes are never shown on the report page; they are emailed (a PDF report
plus a private link with copy-ready fixes) and the email is kept as a lead."""

import pytest
from fastapi.testclient import TestClient
from test_db import FakeSupabase

from app.config import Settings, get_settings
from app.fixlinks import sign
from app.jobs import EMAILS_PER_HOUR, JobStore
from app.leads import CONSENT_TEXT, BadEmail, clean_email
from app.mailer import MailError
from app.main import app, get_audit_runner, get_job_store, get_mailer

FAQ_CODE = '<script type="application/ld+json">\n{"@type": "FAQPage"}\n</script>'
SECRET = "s" * 40
SITE = "https://www.readmysite.test"


async def runner_with_fixes(url, on_progress):
    for key in ["crawlers", "pages", "schema", "score", "questions", "fixes"]:
        on_progress(key)
    return {
        "status": "done",
        "url": url,
        "score": 45,
        "categories": [
            {"key": "structured_data", "label": "Structured data", "points": 8, "max_points": 25}
        ],
        "issues": [
            {
                "id": "faq",
                "severity": "critical",
                "title": "No FAQ",
                "detail": "Add one.",
                "points": 17,
            }
        ],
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


class FakeMailer:
    def __init__(self, fail: bool = False):
        self.sent: list[dict] = []
        self.fail = fail

    async def send(self, *, to, email):
        if self.fail:
            raise MailError("email service said 403 (validation_error)")
        self.sent.append({"to": to, "email": email})


@pytest.fixture
def supabase():
    return FakeSupabase()


@pytest.fixture
def mailer():
    return FakeMailer()


@pytest.fixture(autouse=True)
def reset_overrides():
    yield
    app.dependency_overrides.clear()


def client_with(store, mailer=None, runner=runner_with_fixes) -> TestClient:
    app.dependency_overrides[get_audit_runner] = lambda: runner
    app.dependency_overrides[get_job_store] = lambda: store
    app.dependency_overrides[get_mailer] = lambda: mailer
    app.dependency_overrides[get_settings] = lambda: Settings(fix_link_secret=SECRET, site_url=SITE)
    return TestClient(app)


def start(client) -> str:
    return client.post("/api/audits", json={"url": "dental.example"}).json()["id"]


GOOD = {"email": "Owner@DentalClinic.in", "consent": True}


# ---------- the report page never carries fix code ----------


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


# ---------- asking for the fixes by email ----------


def test_fixes_are_emailed_not_shown_and_the_lead_is_kept(supabase, mailer):
    client = client_with(JobStore(db=supabase.db()), mailer)
    job_id = start(client)

    response = client.post(f"/api/audits/{job_id}/unlock", json=GOOD)
    assert response.status_code == 200
    job = response.json()
    assert job["fixes_emailed"] is True
    assert job["fixes_locked"] is True and "FAQPage" not in str(job)  # still not on the page

    [sent] = mailer.sent
    assert sent["to"] == "Owner@dentalclinic.in"  # domain tidied to lower case
    link = f"{SITE}/fixes/{job_id}?t={sign(SECRET, job_id)}"
    assert link in sent["email"].text and link in sent["email"].html
    assert "45/100" in sent["email"].subject
    pdf_link = f"{SITE}/fixes/{job_id}/report.pdf?t={sign(SECRET, job_id)}"
    assert pdf_link in sent["email"].text and pdf_link in sent["email"].html

    assert supabase.leads == [
        {
            "email": "Owner@dentalclinic.in",
            "audit_id": job_id,
            "site_url": "https://dental.example",
            "consent": CONSENT_TEXT,
        }
    ]
    assert supabase.rows[job_id]["unlocked_at"]  # kept as a record of when fixes were sent


def test_a_report_stays_locked_for_everyone_after_fixes_were_emailed(supabase, mailer):
    client = client_with(JobStore(db=supabase.db()), mailer)
    job_id = start(client)
    client.post(f"/api/audits/{job_id}/unlock", json=GOOD)

    restarted = client_with(JobStore(db=supabase.db()), mailer)
    job = restarted.get(f"/api/audits/{job_id}").json()
    assert job["fixes_locked"] is True and "FAQPage" not in str(job)


def test_a_second_email_gets_its_own_copy(supabase, mailer):
    client = client_with(JobStore(db=supabase.db()), mailer)
    job_id = start(client)
    client.post(f"/api/audits/{job_id}/unlock", json=GOOD)
    client.post(f"/api/audits/{job_id}/unlock", json={**GOOD, "email": "partner@clinic.in"})
    assert [m["to"] for m in mailer.sent] == ["Owner@dentalclinic.in", "partner@clinic.in"]
    assert [lead["email"] for lead in supabase.leads] == [
        "Owner@dentalclinic.in",
        "partner@clinic.in",
    ]


def test_one_address_gets_at_most_three_emails_an_hour(supabase, mailer):
    client = client_with(JobStore(db=supabase.db()), mailer)
    job_id = start(client)
    for _ in range(EMAILS_PER_HOUR):
        assert client.post(f"/api/audits/{job_id}/unlock", json=GOOD).status_code == 200
    response = client.post(f"/api/audits/{job_id}/unlock", json=GOOD)
    assert response.status_code == 429
    assert "inbox" in response.json()["detail"]
    assert len(mailer.sent) == EMAILS_PER_HOUR


def test_the_hourly_limit_works_without_a_database(mailer):
    client = client_with(JobStore(), mailer)
    job_id = start(client)
    codes = [client.post(f"/api/audits/{job_id}/unlock", json=GOOD).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


# ---------- refused requests ----------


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
def test_bad_requests_are_refused_and_nothing_is_kept_or_sent(supabase, mailer, body, message):
    client = client_with(JobStore(db=supabase.db()), mailer)
    response = client.post(f"/api/audits/{start(client)}/unlock", json=body)
    assert response.status_code == 400
    assert message in response.json()["detail"]
    assert supabase.leads == [] and mailer.sent == []


def test_missing_email_is_a_validation_error(mailer):
    client = client_with(JobStore(), mailer)
    response = client.post(f"/api/audits/{start(client)}/unlock", json={"consent": True})
    assert response.status_code == 422


def test_unknown_report_gets_no_email(supabase, mailer):
    client = client_with(JobStore(db=supabase.db()), mailer)
    assert client.post(f"/api/audits/{'e' * 32}/unlock", json=GOOD).status_code == 404
    assert client.post("/api/audits/nonsense/unlock", json=GOOD).status_code == 404
    assert supabase.leads == [] and mailer.sent == []


def test_a_report_without_fixes_has_nothing_to_send(mailer):
    client = client_with(JobStore(), mailer, runner=runner_without_fixes)
    job_id = start(client)
    assert client.get(f"/api/audits/{job_id}").json()["fixes_locked"] is False
    assert client.post(f"/api/audits/{job_id}/unlock", json=GOOD).status_code == 409


def test_no_email_service_means_a_clear_message_and_nothing_kept(supabase):
    client = client_with(JobStore(db=supabase.db()), mailer=None)
    response = client.post(f"/api/audits/{start(client)}/unlock", json=GOOD)
    assert response.status_code == 503
    assert supabase.leads == []


def test_a_failed_send_says_try_again_and_never_logs_the_email(supabase, caplog):
    client = client_with(JobStore(db=supabase.db()), FakeMailer(fail=True))
    response = client.post(f"/api/audits/{start(client)}/unlock", json=GOOD)
    assert response.status_code == 502
    assert "try again" in response.json()["detail"]
    assert "Could not email fixes" in caplog.text
    assert "dentalclinic" not in caplog.text.lower()


def test_email_still_goes_out_if_the_lead_cannot_be_saved(supabase, mailer, caplog):
    supabase.leads_down = True
    client = client_with(JobStore(db=supabase.db()), mailer)
    response = client.post(f"/api/audits/{start(client)}/unlock", json=GOOD)
    assert response.status_code == 200 and len(mailer.sent) == 1
    assert "Could not save the email" in caplog.text
    assert "dentalclinic" not in caplog.text.lower()  # emails never go into the logs


# ---------- the private fixes link ----------


def test_the_private_link_shows_the_fixes(mailer):
    client = client_with(JobStore(), mailer)
    job_id = start(client)
    job = client.get(f"/api/fixes/{job_id}", params={"t": sign(SECRET, job_id)}).json()
    assert job["fixes_locked"] is False
    assert job["result"]["fixes"][0]["code"] == FAQ_CODE
    assert "visitor_hash" not in job and "consent_text" not in job


@pytest.mark.parametrize("token", ["", "0" * 32, "abc", None])
def test_a_wrong_or_missing_signature_reveals_nothing(mailer, token):
    client = client_with(JobStore(), mailer)
    job_id = start(client)
    params = {} if token is None else {"t": token}
    response = client.get(f"/api/fixes/{job_id}", params=params)
    assert response.status_code == 404 and "FAQPage" not in response.text


def test_a_signature_only_works_for_its_own_report(mailer):
    client = client_with(JobStore(), mailer)
    first, second = start(client), start(client)
    response = client.get(f"/api/fixes/{second}", params={"t": sign(SECRET, first)})
    assert response.status_code == 404


def test_the_private_link_is_off_without_a_secret(mailer):
    client = client_with(JobStore(), mailer)
    job_id = start(client)
    app.dependency_overrides[get_settings] = lambda: Settings(fix_link_secret="")
    response = client.get(f"/api/fixes/{job_id}", params={"t": sign("", job_id)})
    assert response.status_code == 404


def test_the_private_pdf_link_downloads_the_report(mailer):
    client = client_with(JobStore(), mailer)
    job_id = start(client)
    response = client.get(f"/api/fixes/{job_id}/report.pdf", params={"t": sign(SECRET, job_id)})
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    assert "ReadMySite-report-dental.example.pdf" in response.headers["content-disposition"]
    assert response.headers["x-robots-tag"] == "noindex"


def test_the_pdf_needs_the_right_signature(mailer):
    client = client_with(JobStore(), mailer)
    job_id = start(client)
    response = client.get(f"/api/fixes/{job_id}/report.pdf", params={"t": "0" * 32})
    assert response.status_code == 404 and not response.content.startswith(b"%PDF")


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
