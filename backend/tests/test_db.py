"""Tests for saved reports (Supabase), using a fake Supabase Data API: no real database."""

import asyncio
import json
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db import DatabaseError, ReportDB
from app.jobs import JobStore, job_from_row
from app.main import app, get_audit_runner, get_job_store

KEY = "sb_secret_test-key-123"
URL = "https://demo.supabase.co"


class FakeSupabase:
    """Enough of Supabase's Data API: audits (upsert, select by id) and leads (insert)."""

    def __init__(self):
        self.rows: dict[str, dict] = {}
        self.leads: list[dict] = []
        self.lead_times: dict[str, list[datetime]] = {}  # Supabase fills created_at itself
        self.requests: list[httpx.Request] = []
        self.down = False
        self.leads_down = False

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.down:
            raise httpx.ConnectError("no route to host")
        if request.headers.get("apikey") != KEY:
            return httpx.Response(401, json={"message": "Invalid API key"})
        if request.url.path == "/rest/v1/leads":
            if self.leads_down:
                return httpx.Response(500, json={"message": "something broke"})
            if request.method == "GET":  # the hourly email limit: this email, since a time
                email = request.url.params["email"].removeprefix("eq.")
                since = datetime.fromisoformat(
                    request.url.params["created_at"].removeprefix("gte.")
                )
                times = self.lead_times.get(email, [])
                return httpx.Response(
                    200, json=[{"created_at": t.isoformat()} for t in times if t >= since]
                )
            assert request.method == "POST"
            lead = json.loads(request.content)
            self.leads.append(lead)
            self.lead_times.setdefault(lead["email"], []).append(datetime.now(UTC))
            return httpx.Response(201)
        assert request.url.path == "/rest/v1/audits"
        if request.method == "POST":
            assert "resolution=merge-duplicates" in request.headers["prefer"]
            row = json.loads(request.content)
            self.rows[row["id"]] = {**self.rows.get(row["id"], {}), **row}
            return httpx.Response(201)
        if request.method == "GET" and "visitor_hash" in request.url.params:
            # the daily-limit count: this visitor, since a time, running or finished
            params = request.url.params
            assert params["status"] == "in.(running,done)"
            visitor = params["visitor_hash"].removeprefix("eq.")
            since = datetime.fromisoformat(params["created_at"].removeprefix("gte."))
            starts = sorted(
                r["created_at"]
                for r in self.rows.values()
                if r.get("visitor_hash") == visitor
                and r["status"] in ("running", "done")
                and datetime.fromisoformat(r["created_at"]) >= since
            )
            return httpx.Response(200, json=[{"created_at": s} for s in starts])
        if request.method == "GET":
            wanted = request.url.params["id"].removeprefix("eq.")
            fields = request.url.params["select"].split(",")
            row = self.rows.get(wanted)
            return httpx.Response(200, json=[{f: row.get(f) for f in fields}] if row else [])
        return httpx.Response(405)

    def db(self, key: str = KEY) -> ReportDB:
        return ReportDB(URL, key, transport=httpx.MockTransport(self.handler))


@pytest.fixture
def supabase():
    return FakeSupabase()


@pytest.fixture(autouse=True)
def reset_overrides():
    yield
    app.dependency_overrides.clear()


async def finished_runner(url, on_progress):
    for key in ["crawlers", "pages", "schema", "score", "questions", "fixes"]:
        on_progress(key)
    return {"status": "done", "url": url, "score": 74, "issues": []}


def client_with(store, runner=finished_runner) -> TestClient:
    app.dependency_overrides[get_audit_runner] = lambda: runner
    app.dependency_overrides[get_job_store] = lambda: store
    return TestClient(app)


# ---------- saving and loading ----------


def test_finished_report_is_saved_and_survives_a_restart(supabase):
    client = client_with(JobStore(db=supabase.db()))
    job_id = client.post("/api/audits", json={"url": "dental.example"}).json()["id"]

    saved = supabase.rows[job_id]
    assert saved["status"] == "done" and saved["score"] == 74
    assert saved["report"]["url"] == "https://dental.example"
    assert saved["steps"]["pages"] == "done" and saved["finished_at"]

    # "Restart": a brand-new, empty store. The link still works, from the database.
    restarted = client_with(JobStore(db=supabase.db()))
    job = restarted.get(f"/api/audits/{job_id}").json()
    assert job["status"] == "done"
    assert job["result"]["score"] == 74
    assert [s["state"] for s in job["steps"]] == ["done"] * 6


def test_a_check_is_saved_when_it_starts(supabase):
    store = JobStore(db=supabase.db())
    job = store.create("https://dental.example")
    asyncio.run(store.save(job))
    assert supabase.rows[job.id]["status"] == "running"
    assert supabase.rows[job.id]["finished_at"] is None


def test_the_key_goes_only_in_the_apikey_header(supabase):
    client_with(JobStore(db=supabase.db())).post("/api/audits", json={"url": "dental.example"})
    for request in supabase.requests:
        assert request.headers["apikey"] == KEY
        assert KEY not in str(request.url)
        assert KEY.encode() not in request.content


def test_unknown_id_is_404(supabase):
    response = client_with(JobStore(db=supabase.db())).get(f"/api/audits/{'a' * 32}")
    assert response.status_code == 404


@pytest.mark.parametrize("bad_id", ["does-not-exist", "A" * 32, "a" * 31, "eq.x,or=(id.neq.0)"])
def test_odd_looking_ids_never_reach_the_database(supabase, bad_id):
    response = client_with(JobStore(db=supabase.db())).get(f"/api/audits/{bad_id}")
    assert response.status_code == 404
    assert supabase.requests == []


# ---------- when things go wrong ----------


def test_database_down_does_not_break_a_check(supabase, caplog):
    supabase.down = True
    client = client_with(JobStore(db=supabase.db()))
    started = client.post("/api/audits", json={"url": "dental.example"})
    assert started.status_code == 202
    job = client.get(f"/api/audits/{started.json()['id']}").json()  # still in memory
    assert job["status"] == "done"
    assert "Could not save check" in caplog.text
    assert KEY not in caplog.text


def test_database_down_when_opening_an_old_link_is_503_not_404(supabase):
    supabase.down = True
    response = client_with(JobStore(db=supabase.db())).get(f"/api/audits/{'b' * 32}")
    assert response.status_code == 503
    assert "try again" in response.json()["detail"]


def test_wrong_key_is_reported_without_showing_the_key(supabase):
    store = JobStore(db=supabase.db(key="sb_secret_wrong"))
    with pytest.raises(DatabaseError) as error:
        asyncio.run(store.db.load_audit("c" * 32))
    assert "401" in str(error.value)
    assert "sb_secret_wrong" not in str(error.value)


# ---------- rebuilding a saved check ----------


def row(status, created_at, report=None, steps=None):
    return {
        "id": "d" * 32,
        "url": "https://dental.example",
        "status": status,
        "report": report,
        "steps": steps,
        "created_at": created_at.isoformat(),
    }


def test_a_check_cut_off_by_a_restart_says_so():
    long_ago = datetime.now(UTC) - timedelta(minutes=30)
    job = job_from_row(row("running", long_ago, steps={"crawlers": "done", "pages": "running"}))
    assert job.status == "failed"
    assert "interrupted" in job.result["message"]
    assert job.step_states["crawlers"] == "done"
    assert job.step_states["pages"] == "skipped"


def test_a_recent_running_check_is_left_running():
    job = job_from_row(row("running", datetime.now(UTC)))
    assert job.status == "running" and job.result is None


def test_blocked_check_keeps_its_saved_steps():
    steps = {"crawlers": "done", "pages": "skipped"}
    job = job_from_row(row("blocked", datetime.now(UTC), {"status": "blocked"}, steps))
    assert job.status == "blocked"
    assert job.step_states["pages"] == "skipped"


# ---------- settings ----------


def test_no_database_without_settings():
    assert ReportDB.from_settings(Settings()) is None
    placeholder = Settings(supabase_url="https://your-project.supabase.co", supabase_key="x")
    assert ReportDB.from_settings(placeholder) is None


def test_settings_and_database_never_show_the_key():
    settings = Settings(supabase_url=URL, supabase_key=KEY)
    db = ReportDB.from_settings(settings)
    assert db is not None
    assert KEY not in repr(settings) and "database=set" in repr(settings)
    assert KEY not in repr(db)
