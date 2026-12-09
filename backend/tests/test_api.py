"""Tests for the audit API: POST /api/audits and GET /api/audits/{id}."""

import httpx
import pytest
from fastapi.testclient import TestClient

from app.audit import run_audit
from app.jobs import JobStore
from app.main import app, get_audit_runner, get_job_store

STEP_KEYS = ["crawlers", "pages", "schema", "score", "questions", "fixes"]


@pytest.fixture
def store():
    return JobStore()


def client_with(runner, store) -> TestClient:
    app.dependency_overrides[get_audit_runner] = lambda: runner
    app.dependency_overrides[get_job_store] = lambda: store
    return TestClient(app)


@pytest.fixture(autouse=True)
def reset_overrides():
    yield
    app.dependency_overrides.clear()


async def finished_runner(url, on_progress):
    for key in STEP_KEYS:
        on_progress(key)
    return {"status": "done", "url": url, "score": 74}


def states(job: dict) -> list[str]:
    return [step["state"] for step in job["steps"]]


# ---------- starting and reading a check ----------


def test_start_answers_at_once_then_report_is_ready(store):
    client = client_with(finished_runner, store)

    started = client.post("/api/audits", json={"url": "dental.example"})
    assert started.status_code == 202
    job = started.json()
    assert job["status"] == "running"
    assert job["url"] == "https://dental.example"
    assert states(job) == ["waiting"] * 6
    assert [s["label"] for s in job["steps"]][0] == "Checking AI crawler access"

    # (TestClient runs the background check before returning, so it's finished now.)
    finished = client.get(f"/api/audits/{job['id']}").json()
    assert finished["status"] == "done"
    assert finished["result"]["score"] == 74
    assert states(finished) == ["done"] * 6


@pytest.mark.parametrize(
    ("url", "message"),
    [
        ("ftp://example.com", "Only http and https"),
        ("https://example.com:22", "normal website ports"),
        ("   ", "Enter a website address"),
    ],
)
def test_bad_addresses_are_refused_with_a_clear_message(store, url, message):
    response = client_with(finished_runner, store).post("/api/audits", json={"url": url})
    assert response.status_code == 400
    assert message in response.json()["detail"]


def test_missing_or_empty_url_is_a_validation_error(store):
    client = client_with(finished_runner, store)
    assert client.post("/api/audits", json={}).status_code == 422
    assert client.post("/api/audits", json={"url": ""}).status_code == 422


def test_unknown_job_is_404(store):
    response = client_with(finished_runner, store).get("/api/audits/does-not-exist")
    assert response.status_code == 404


# ---------- checks that end early ----------


def test_blocked_site_marks_unfinished_steps_skipped(store):
    async def blocked_runner(url, on_progress):
        on_progress("crawlers")
        on_progress("pages")
        return {"status": "blocked", "reason": "blocked", "message": "This site blocked our check"}

    client = client_with(blocked_runner, store)
    job_id = client.post("/api/audits", json={"url": "blocked.example"}).json()["id"]
    job = client.get(f"/api/audits/{job_id}").json()
    assert job["status"] == "blocked"
    assert states(job) == ["done", "skipped", "skipped", "skipped", "skipped", "skipped"]


def test_unexpected_error_becomes_a_friendly_failure(store):
    async def broken_runner(url, on_progress):
        raise RuntimeError("bug")

    client = client_with(broken_runner, store)
    job_id = client.post("/api/audits", json={"url": "example.com"}).json()["id"]
    job = client.get(f"/api/audits/{job_id}").json()
    assert job["status"] == "failed"
    assert "Something went wrong" in job["result"]["message"]


def test_old_jobs_are_forgotten_when_the_store_is_full():
    store = JobStore(max_jobs=2)
    first, second, third = (store.create(f"https://{n}.example") for n in "abc")
    assert store.get(first.id) is None
    assert store.get(second.id) is not None and store.get(third.id) is not None


# ---------- end to end: the real audit on a fake website ----------


def test_real_audit_end_to_end(store):
    home = (
        "<html><head><title>Acme Plumbing | Plumber in Pune</title></head><body>"
        "<p>Acme Plumbing is a 24-hour plumber in Pune.</p></body></html>"
    )

    def fake_site(request):
        return httpx.Response(200, html=home) if request.url.path == "/" else httpx.Response(404)

    async def public_ip(host):
        return ["93.184.216.34"]

    async def runner(url, on_progress):
        async with httpx.AsyncClient(transport=httpx.MockTransport(fake_site)) as fake:
            return await run_audit(url, client=fake, resolver=public_ip, on_progress=on_progress)

    client = client_with(runner, store)
    job_id = client.post("/api/audits", json={"url": "acme.example"}).json()["id"]
    job = client.get(f"/api/audits/{job_id}").json()

    assert job["status"] == "done"
    result = job["result"]
    assert result["answer_first"]["words_before_answer"] == 0
    assert sum(i["points"] for i in result["issues"]) == 100 - result["score"]
    assert result["questions"]["status"] == "skipped"  # no AI set up in this test
    assert states(job) == ["done", "done", "done", "done", "skipped", "skipped"]


# ---------- CORS: only our own website may call the API from a browser ----------


def test_our_website_is_allowed(store):
    response = client_with(finished_runner, store).options(
        "/api/audits",
        headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"},
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


@pytest.mark.parametrize(
    "origin", ["http://127.0.0.1:3000", "http://localhost:3001", "http://localhost"]
)
def test_our_website_on_this_computer_is_allowed_on_any_port(store, origin):
    response = client_with(finished_runner, store).options(
        "/api/audits", headers={"Origin": origin, "Access-Control-Request-Method": "POST"}
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin


@pytest.mark.parametrize(
    "origin",
    ["https://evil.example", "http://localhost.evil.example", "http://127.0.0.1.evil.example"],
)
def test_lookalike_addresses_are_not_allowed(store, origin):
    response = client_with(finished_runner, store).options(
        "/api/audits", headers={"Origin": origin, "Access-Control-Request-Method": "POST"}
    )
    assert "access-control-allow-origin" not in response.headers


def test_other_websites_are_not_allowed(store):
    response = client_with(finished_runner, store).options(
        "/api/audits",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in response.headers


def test_allowed_origins_from_env(monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("ALLOWED_ORIGINS", "http://localhost:3000, https://answerready.app/")
    assert get_settings().allowed_origins == ("http://localhost:3000", "https://answerready.app")


# ---------- choosing the site type ----------


def test_a_check_can_be_run_as_a_chosen_site_type(store):
    seen = {}

    async def runner(url, on_progress, site_type="auto"):
        seen["site_type"] = site_type
        return {"status": "done", "url": url, "score": 50}

    client = client_with(runner, store)
    client.post("/api/audits", json={"url": "priya.example", "site_type": "personal"})
    assert seen["site_type"] == "personal"
    client.post("/api/audits", json={"url": "priya.example"})
    assert seen["site_type"] == "auto"  # not passed on: the runner decides


def test_an_unknown_site_type_is_refused(store):
    response = client_with(finished_runner, store).post(
        "/api/audits", json={"url": "priya.example", "site_type": "shop"}
    )
    assert response.status_code == 422
