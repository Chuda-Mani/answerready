"""Audit jobs: keeps track of running and finished checks.

A check takes 5-30 seconds, so the API starts it in the background and answers at once
with a job id. The website then asks for the job every second or so ("polling") to show
progress and, at the end, the report.

Running jobs live in memory (progress is asked for every second, so memory is fastest).
When the database is set up, each job is also saved when it starts and when it ends, so a
report link keeps working after a server restart or the next day.
"""

from __future__ import annotations

import logging
import uuid
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from app.audit import STEPS
from app.db import DatabaseError, ReportDB
from app.leads import CONSENT_TEXT

logger = logging.getLogger(__name__)

MAX_JOBS = 500  # oldest jobs are forgotten first, so memory can't fill up
# A saved job still "running" but not in memory was cut off by a server restart.
# (Wait a few minutes first, in case another server process is still running it.)
STALE_AFTER = timedelta(minutes=5)
# Daily limit: only checks that are running or finished count (failed ones used no AI).
COUNTED_STATUSES = ("running", "done")
COUNT_WINDOW = timedelta(hours=24)
# Fixes emails: at most EMAILS_PER_HOUR to one address, so nobody can flood someone's inbox.
EMAILS_PER_HOUR = 3
EMAIL_WINDOW = timedelta(hours=1)
INTERRUPTED = {
    "status": "failed",
    "reason": "interrupted",
    "message": "This check was interrupted because our server restarted. Please run it again.",
}

# A runner is run_audit (or a fake one in tests): (url, on_progress=...) -> report dict
AuditRunner = Callable[..., Awaitable[dict]]


@dataclass
class Job:
    id: str
    url: str
    status: str = "running"  # "running", then "done", "blocked" or "failed"
    step_states: dict[str, str] = field(
        default_factory=lambda: {key: "waiting" for key, _ in STEPS}
    )  # each step: "waiting", "running", "done" or "skipped"
    result: dict | None = None
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    unlocked_at: str | None = None  # when fixes were first emailed (step 5c); kept as a record
    visitor_hash: str | None = None  # who started it, as a keyed hash (step 5d); never sent out

    @property
    def has_fixes(self) -> bool:
        return bool(self.result and self.result.get("fixes"))

    @property
    def fixes_locked(self) -> bool:
        """The public report never carries fix code: fixes are only emailed (with a private
        link). So any report with fixes is locked, for everyone who opens its link."""
        return self.has_fixes

    def to_dict(self, *, full: bool = False, with_fixes: bool = False) -> dict:
        """The job as JSON. Fix code is removed (only titles, points and where-to-paste notes
        stay) unless full=True (the database save) or with_fixes=True (the private fixes link)."""
        show_code = full or with_fixes or not self.has_fixes
        data = {
            "id": self.id,
            "url": self.url,
            "status": self.status,
            "created_at": self.created_at,
            "unlocked_at": self.unlocked_at,
            "steps": [
                {"key": key, "label": label, "state": self.step_states[key]} for key, label in STEPS
            ],
            "result": self.result if show_code else _without_fix_code(self.result),
            "fixes_locked": not show_code,
        }
        if not show_code:
            data["consent_text"] = CONSENT_TEXT
        if full:
            data["visitor_hash"] = self.visitor_hash  # database only, never to the browser
        return data

    def start_step(self, key: str) -> None:
        """Mark the running step done and `key` as running."""
        for step, state in self.step_states.items():
            if state == "running":
                self.step_states[step] = "done"
        if key in self.step_states:
            self.step_states[key] = "running"

    def finish(self, result: dict) -> None:
        self.result = result
        self.status = result.get("status", "failed")
        for step, state in self.step_states.items():
            if state == "running":
                self.step_states[step] = "done" if self.status == "done" else "skipped"
            elif state == "waiting":
                self.step_states[step] = "skipped"


def _without_fix_code(result: dict) -> dict:
    """A copy of the report whose fixes keep their title, points and notes, but not the code."""
    locked = [
        {**fix, "code": "", "placeholders": [], "lines": fix.get("code", "").count("\n") + 1}
        for fix in result.get("fixes", [])
    ]
    return {**result, "fixes": locked}


def job_from_row(row: dict, now: datetime | None = None) -> Job:
    """Rebuild a job from its saved database row."""
    job = Job(id=row["id"], url=row["url"], created_at=row["created_at"])
    job.unlocked_at = row.get("unlocked_at")
    job.visitor_hash = row.get("visitor_hash")  # kept, so saving again doesn't erase it
    for key, state in (row.get("steps") or {}).items():
        if key in job.step_states:
            job.step_states[key] = state
    if row["status"] != "running":
        job.status = row["status"]
        job.result = row.get("report")
        return job
    started = datetime.fromisoformat(row["created_at"])
    if (now or datetime.now(UTC)) - started > STALE_AFTER:
        job.finish({**INTERRUPTED, "url": row["url"]})
    return job


class JobStore:
    def __init__(self, max_jobs: int = MAX_JOBS, db: ReportDB | None = None):
        self.max_jobs = max_jobs
        self.db = db  # None = memory only (tests, or no database set up)
        self._jobs: OrderedDict[str, Job] = OrderedDict()
        # When each email asked for fixes (fallback for the hourly limit if the database is down)
        self._fix_requests: dict[str, list[datetime]] = {}

    def create(self, url: str, visitor_hash: str | None = None) -> Job:
        job = Job(id=uuid.uuid4().hex, url=url, visitor_hash=visitor_hash)
        self._jobs[job.id] = job
        while len(self._jobs) > self.max_jobs:
            self._jobs.popitem(last=False)  # forget the oldest
        return job

    def get(self, job_id: str) -> Job | None:
        """A job from memory only."""
        return self._jobs.get(job_id)

    async def find(self, job_id: str) -> Job | None:
        """A job from memory, else from the database. Raises DatabaseError if it's down."""
        job = self.get(job_id)
        if job is not None or self.db is None:
            return job
        row = await self.db.load_audit(job_id)
        return job_from_row(row) if row else None

    async def recent_starts(self, visitor_hash: str, now: datetime | None = None) -> list[datetime]:
        """When this visitor started checks that count toward the daily limit (running or
        finished) in the last 24 hours. Uses the database when there is one; if it's down,
        falls back to what this server remembers rather than blocking real visitors."""
        since = (now or datetime.now(UTC)) - COUNT_WINDOW
        if self.db is not None:
            try:
                starts = await self.db.recent_audits(visitor_hash, since.isoformat())
                return [datetime.fromisoformat(s) for s in starts]
            except DatabaseError as exc:
                logger.warning("Could not count recent checks: %s", exc)
        return [
            started
            for job in self._jobs.values()
            if job.visitor_hash == visitor_hash
            and job.status in COUNTED_STATUSES
            and (started := datetime.fromisoformat(job.created_at)) >= since
        ]

    async def save(self, job: Job) -> None:
        """Save a job to the database, if there is one. A failure is logged, never raised:
        the check itself still works, only the saved copy is missing."""
        if self.db is None:
            return
        try:
            await self.db.save_audit(job.to_dict(full=True))
        except DatabaseError as exc:
            logger.warning("Could not save check %s: %s", job.id, exc)

    async def recent_fix_requests(self, email: str, now: datetime | None = None) -> int:
        """How many times this email asked for fixes in the last hour (the email limit).
        Uses the database when there is one; if it's down, what this server remembers."""
        now = now or datetime.now(UTC)
        since = now - EMAIL_WINDOW
        if self.db is not None:
            try:
                return await self.db.recent_lead_count(email, since.isoformat())
            except DatabaseError as exc:
                logger.warning("Could not count recent fix emails: %s", exc)
        return sum(1 for when in self._fix_requests.get(email, []) if when >= since)

    async def unlock(self, job: Job, email: str) -> None:
        """Record that fixes were requested: keep the email as a lead (with the consent text)
        and remember when fixes were first sent. Database trouble is logged (never the email
        itself) and doesn't stop the email from going out."""
        self._fix_requests.setdefault(email, []).append(datetime.now(UTC))
        if job.unlocked_at is None:
            job.unlocked_at = datetime.now(UTC).isoformat()
            await self.save(job)
        if self.db is None:
            return
        try:
            await self.db.save_lead(
                email=email, audit_id=job.id, site_url=job.url, consent=CONSENT_TEXT
            )
        except DatabaseError as exc:
            logger.warning("Could not save the email for check %s: %s", job.id, exc)


async def run_job(job: Job, runner: AuditRunner, store: JobStore | None = None) -> None:
    """Run one audit and store its result on the job. Never raises."""
    try:
        result = await runner(job.url, on_progress=job.start_step)
    except Exception:  # a bug or surprise must not leave the job "running" forever
        logger.exception("Audit failed for %s", job.url)
        result = {
            "status": "failed",
            "reason": "error",
            "message": "Something went wrong while checking this site. Please try again.",
            "url": job.url,
        }
    job.finish(result)
    if store is not None:
        await store.save(job)
