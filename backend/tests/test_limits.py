"""Tests for step 5d: a few free checks per visitor per 24 hours."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request
from test_db import FakeSupabase

from app.config import Settings, get_settings
from app.jobs import JobStore
from app.limits import (
    UNKNOWN_VISITOR,
    LimitReached,
    check_allowed,
    is_local,
    is_owner,
    visitor_hash,
    visitor_ip,
)
from app.main import app, get_audit_runner, get_job_store

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)


async def done_runner(url, on_progress):
    return {"status": "done", "url": url, "score": 60, "issues": []}


async def failing_runner(url, on_progress):
    return {"status": "failed", "reason": "unreachable", "message": "Site down", "url": url}


@pytest.fixture(autouse=True)
def reset_overrides():
    yield
    app.dependency_overrides.clear()


def client_with(store, runner=done_runner, settings=None, host="203.0.113.7") -> TestClient:
    app.dependency_overrides[get_audit_runner] = lambda: runner
    app.dependency_overrides[get_job_store] = lambda: store
    app.dependency_overrides[get_settings] = lambda: settings or Settings(visitor_hash_secret="s")
    return TestClient(app, client=(host, 50000))


def check(client, site="dental.example", headers=None):
    return client.post("/api/audits", json={"url": site}, headers=headers or {})


# ---------- through the API ----------


def test_the_fourth_check_in_a_day_is_refused_kindly():
    client = client_with(JobStore())
    for n in range(3):
        assert check(client, f"site{n}.example").status_code == 202
    response = check(client, "site4.example")
    assert response.status_code == 429
    assert "used your 3 free checks for today" in response.json()["detail"]
    assert "in about 24 hours" in response.json()["detail"]
    assert int(response.headers["retry-after"]) > 23 * 3600


def test_other_visitors_are_not_affected():
    store = JobStore()
    first = client_with(store, host="203.0.113.7")
    for _ in range(3):
        check(first)
    assert check(first).status_code == 429
    assert check(client_with(store, host="198.51.100.9")).status_code == 202


def test_failed_checks_do_not_use_up_free_checks():
    client = client_with(JobStore(), runner=failing_runner)
    for _ in range(5):
        assert check(client).status_code == 202


def test_a_bad_address_is_reported_as_such_even_at_the_limit():
    client = client_with(JobStore())
    for _ in range(3):
        check(client)
    response = check(client, "ftp://dental.example")
    assert response.status_code == 400  # the typo message, not "come back tomorrow"


def test_this_computer_is_never_limited():
    client = client_with(JobStore(), host="127.0.0.1")
    for _ in range(6):
        assert check(client).status_code == 202


def test_the_limit_can_be_changed_or_switched_off():
    client = client_with(JobStore(), settings=Settings(free_checks_per_day=1))
    assert check(client).status_code == 202
    assert check(client).status_code == 429
    client = client_with(JobStore(), settings=Settings(free_checks_per_day=0))
    for _ in range(5):
        assert check(client).status_code == 202


def test_behind_the_host_proxy_the_real_address_counts_and_fakes_are_ignored():
    settings = Settings(trusted_proxy_hops=1, visitor_hash_secret="s")
    store = JobStore()
    proxy = client_with(store, settings=settings, host="10.0.0.5")  # the hosting proxy
    for n in range(3):
        # The visitor tries a different fake address each time; the proxy adds the real one.
        headers = {"X-Forwarded-For": f"1.2.3.{n}, 203.0.113.7"}
        assert check(proxy, headers=headers).status_code == 202
    assert check(proxy, headers={"X-Forwarded-For": "9.9.9.9, 203.0.113.7"}).status_code == 429
    assert check(proxy, headers={"X-Forwarded-For": "198.51.100.9"}).status_code == 202


# ---------- with the database ----------


def test_the_count_survives_a_restart_and_the_hash_stays_private():
    supabase = FakeSupabase()
    client = client_with(JobStore(db=supabase.db()))
    job = None
    for _ in range(3):
        job = check(client).json()
    assert "visitor_hash" not in job  # never sent to the browser
    saved = supabase.rows[job["id"]]["visitor_hash"]
    assert saved and "203.0.113.7" not in saved  # stored as a hash, not the address

    restarted = client_with(JobStore(db=supabase.db()))  # empty memory
    assert check(restarted).status_code == 429


def test_unlocking_an_old_report_keeps_its_visitor_hash():
    supabase = FakeSupabase()

    async def with_fixes(url, on_progress):
        fix = {"id": "llms", "issue_ids": [], "title": "t", "where": "w", "code": "c",
               "written_by": "code", "placeholders": []}  # fmt: skip
        return {"status": "done", "url": url, "score": 60, "issues": [], "fixes": [fix]}

    job_id = check(client_with(JobStore(db=supabase.db()), runner=with_fixes)).json()["id"]
    before = supabase.rows[job_id]["visitor_hash"]
    restarted = client_with(JobStore(db=supabase.db()))
    restarted.post(f"/api/audits/{job_id}/unlock", json={"email": "a@clinic.in", "consent": True})
    assert supabase.rows[job_id]["visitor_hash"] == before


def test_database_down_lets_visitors_through():
    supabase = FakeSupabase()
    supabase.down = True
    client = client_with(JobStore(db=supabase.db()))
    assert check(client).status_code == 202


# ---------- the pieces ----------


def test_under_the_limit_is_allowed():
    check_allowed([NOW - timedelta(hours=1)] * 2, limit=3, now=NOW)
    check_allowed([], limit=3, now=NOW)
    check_allowed([NOW] * 10, limit=0, now=NOW)  # 0 = no limit


@pytest.mark.parametrize(
    ("oldest_hours_ago", "wait_text"),
    [(1, "in about 23 hours"), (23, "in about 1 hour"), (23.5, "in about 30 minutes")],
)
def test_the_message_says_when_the_next_check_frees_up(oldest_hours_ago, wait_text):
    starts = [NOW - timedelta(hours=oldest_hours_ago), NOW, NOW]
    with pytest.raises(LimitReached) as limit:
        check_allowed(starts, limit=3, now=NOW)
    assert wait_text in str(limit.value)


def request_from(host, forwarded=None):
    headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded else []
    return Request({"type": "http", "client": (host, 1234), "headers": headers})


def test_visitor_ip():
    assert visitor_ip(request_from("203.0.113.7", "1.1.1.1"), trusted_proxy_hops=0) == "203.0.113.7"
    assert visitor_ip(request_from("10.0.0.5", "1.1.1.1, 203.0.113.7"), 1) == "203.0.113.7"
    assert visitor_ip(request_from("10.0.0.5", "203.0.113.7, 10.0.0.9"), 2) == "203.0.113.7"
    assert visitor_ip(request_from("10.0.0.5"), 1) == UNKNOWN_VISITOR  # header missing


def test_visitor_hash_is_private_and_stable():
    first = visitor_hash("203.0.113.7", "secret-a")
    assert first == visitor_hash("203.0.113.7", "secret-a")
    assert first != visitor_hash("203.0.113.7", "secret-b")
    assert first != visitor_hash("203.0.113.8", "secret-a")
    assert len(first) == 32 and "203" not in first


@pytest.mark.parametrize(
    ("ip", "local"),
    [("127.0.0.1", True), ("::1", True), ("203.0.113.7", False), ("testclient", False)],
)
def test_is_local(ip, local):
    assert is_local(ip) is local


def test_client_ip_diagnostic_is_off_by_default_and_logs_when_switched_on(caplog):
    caplog.set_level("INFO", logger="uvicorn.error")
    client = client_with(JobStore(), settings=Settings(trusted_proxy_hops=1), host="10.0.0.5")
    check(client, headers={"X-Forwarded-For": "1.2.3.4, 203.0.113.7"})
    assert "client-ip check" not in caplog.text
    on = Settings(trusted_proxy_hops=1, debug_client_ip=True)
    client = client_with(JobStore(), settings=on, host="10.0.0.5")
    check(client, headers={"X-Forwarded-For": "1.2.3.4, 203.0.113.7"})
    assert "chosen=203.0.113.7" in caplog.text


# The chain measured on Render: what the visitor sent, then Cloudflare's view of the visitor,
# then Cloudflare's address, then Render's internal address. (Documentation-only addresses.)
RENDER_CHAIN = "6.6.6.6, 203.0.113.7, 162.158.235.79, 10.28.62.74"


def request_with(headers: dict[str, str], host: str = "10.237.24.72") -> Request:
    raw = [(k.lower().encode(), v.encode()) for k, v in headers.items()]
    return Request({"type": "http", "client": (host, 1234), "headers": raw})


def test_on_render_the_visitor_is_third_from_the_end():
    assert visitor_ip(request_with({"X-Forwarded-For": RENDER_CHAIN}), 3) == "203.0.113.7"


def test_the_edge_networks_own_header_is_preferred():
    request = request_with({"X-Forwarded-For": RENDER_CHAIN, "CF-Connecting-IP": "198.51.100.4"})
    assert visitor_ip(request, 3, "cf-connecting-ip") == "198.51.100.4"


def test_a_missing_or_garbled_edge_header_falls_back_to_counting():
    request = request_with({"X-Forwarded-For": RENDER_CHAIN, "CF-Connecting-IP": "not-an-ip"})
    assert visitor_ip(request, 3, "cf-connecting-ip") == "203.0.113.7"
    request = request_with({"X-Forwarded-For": RENDER_CHAIN})
    assert visitor_ip(request, 3, "cf-connecting-ip") == "203.0.113.7"


def test_never_falls_back_to_something_a_visitor_could_fake():
    # Too few entries, or junk where the address should be: a shared "unknown", never the
    # connection address (a server told to trust forwarded headers may have rewritten it).
    assert visitor_ip(request_with({"X-Forwarded-For": "127.0.0.1"}, host="127.0.0.1"), 3) == (
        UNKNOWN_VISITOR
    )
    assert visitor_ip(request_with({"X-Forwarded-For": "junk, 1.1.1.1, 2.2.2.2"}), 3) == (
        UNKNOWN_VISITOR
    )
    assert is_local(UNKNOWN_VISITOR) is False


def test_behind_a_proxy_nobody_counts_as_local():
    # On the host every request arrives through a local relay (connection 127.0.0.1).
    settings = Settings(client_ip_header="cf-connecting-ip", visitor_hash_secret="s")
    client = client_with(JobStore(), settings=settings, host="127.0.0.1")
    for _ in range(3):
        assert check(client).status_code == 202
    assert check(client).status_code == 429


# ---------- owner pass (the owner's own outreach checks) ----------

OWNER = "a-long-owner-pass-for-tests-0123456789"


def test_owner_pass_skips_the_daily_limit():
    client = client_with(JobStore(), settings=Settings(visitor_hash_secret="s", owner_pass=OWNER))
    for n in range(6):
        response = check(client, f"site{n}.example", headers={"X-Owner-Pass": OWNER})
        assert response.status_code == 202


def test_wrong_or_missing_owner_pass_is_limited_as_usual():
    client = client_with(JobStore(), settings=Settings(visitor_hash_secret="s", owner_pass=OWNER))
    for _ in range(3):
        check(client)
    assert check(client, headers={"X-Owner-Pass": "wrong-pass-wrong-pass-wrong"}).status_code == 429
    assert check(client).status_code == 429


@pytest.mark.parametrize("configured", ["", "too-short"])
def test_owner_pass_is_off_when_not_set_or_too_short(configured):
    client = client_with(
        JobStore(), settings=Settings(visitor_hash_secret="s", owner_pass=configured)
    )
    for _ in range(3):
        check(client, headers={"X-Owner-Pass": configured})
    assert check(client, headers={"X-Owner-Pass": configured}).status_code == 429


def test_is_owner_compares_exactly():
    assert is_owner(OWNER, OWNER)
    assert not is_owner(OWNER[:-1], OWNER)
    assert not is_owner("", OWNER)
    assert not is_owner(OWNER, "")


def test_browsers_may_send_the_owner_pass_header():
    # The allowed origins are read when the app starts; in tests that is localhost:3000.
    client = client_with(JobStore())
    response = client.options(
        "/api/audits",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,x-owner-pass",
        },
    )
    assert response.status_code == 200
    assert "x-owner-pass" in response.headers["access-control-allow-headers"].lower()
