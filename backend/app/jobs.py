"""Audit jobs: keeps track of running and finished checks.

A check takes 5-30 seconds, so the API starts it in the background and answers at once
with a job id. The website then asks for the job every second or so ("polling") to show
progress and, at the end, the report.

Jobs live in memory: simple, but they disappear when the server restarts.
Step 5 replaces this with the Supabase database.
"""

from __future__ import annotations

import logging
import uuid
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.audit import STEPS

logger = logging.getLogger(__name__)

MAX_JOBS = 500  # oldest jobs are forgotten first, so memory can't fill up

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

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "url": self.url,
            "status": self.status,
            "created_at": self.created_at,
            "steps": [
                {"key": key, "label": label, "state": self.step_states[key]} for key, label in STEPS
            ],
            "result": self.result,
        }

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


class JobStore:
    def __init__(self, max_jobs: int = MAX_JOBS):
        self.max_jobs = max_jobs
        self._jobs: OrderedDict[str, Job] = OrderedDict()

    def create(self, url: str) -> Job:
        job = Job(id=uuid.uuid4().hex, url=url)
        self._jobs[job.id] = job
        while len(self._jobs) > self.max_jobs:
            self._jobs.popitem(last=False)  # forget the oldest
        return job

    def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)


async def run_job(job: Job, runner: AuditRunner) -> None:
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
