"""Saved reports in the Supabase database.

Supabase gives every table a web address (its "Data API"), so saving and loading are plain
HTTPS requests with httpx: no extra library. Tables are created by db/schema.sql.

The secret key goes only in the `apikey` request header. It is never logged or printed.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime

import httpx

from app.config import Settings

logger = logging.getLogger(__name__)

TIMEOUT = httpx.Timeout(10.0)


class DatabaseError(Exception):
    """The database could not be reached or refused the request (details are logged)."""


class ReportDB:
    def __init__(self, url: str, key: str, transport: httpx.AsyncBaseTransport | None = None):
        self._base = f"{url.rstrip('/')}/rest/v1"
        self._key = key
        self._transport = transport  # tests pass a fake one

    def __repr__(self) -> str:  # never show the key
        return f"ReportDB({self._base!r})"

    @classmethod
    def from_settings(cls, settings: Settings) -> ReportDB | None:
        """The database, or None when it isn't set up (then reports stay in memory)."""
        if not settings.supabase_url or not settings.supabase_key:
            return None
        if "your-project" in settings.supabase_url:  # the placeholder from .env.example
            return None
        return cls(settings.supabase_url, settings.supabase_key)

    async def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        headers = {"apikey": self._key, **kwargs.pop("headers", {})}
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT, transport=self._transport) as client:
                response = await client.request(
                    method, f"{self._base}/{path}", headers=headers, **kwargs
                )
        except httpx.HTTPError as exc:
            raise DatabaseError(f"database unreachable: {type(exc).__name__}") from exc
        if response.status_code >= 400:
            # Supabase's error body explains the problem and never contains our key.
            raise DatabaseError(f"database said {response.status_code}: {response.text[:300]}")
        return response

    async def save_audit(self, job: dict) -> None:
        """Insert or update one check (a job's to_dict())."""
        result = job.get("result") or {}
        score = result.get("score")
        row = {
            "id": job["id"],
            "url": job["url"],
            "status": job["status"],
            "score": score if isinstance(score, int) else None,
            "report": job.get("result"),
            "steps": {step["key"]: step["state"] for step in job.get("steps", [])},
            "created_at": job["created_at"],
            "finished_at": None if job["status"] == "running" else datetime.now(UTC).isoformat(),
            "unlocked_at": job.get("unlocked_at"),
            "visitor_hash": job.get("visitor_hash"),
        }
        await self._request(
            "POST",
            "audits",
            json=row,
            # "upsert": insert, or update the row if this id is already saved
            headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
        )

    async def load_audit(self, audit_id: str) -> dict | None:
        """One saved check as a database row, or None if there is no such id."""
        response = await self._request(
            "GET",
            "audits",
            params={
                "id": f"eq.{audit_id}",
                "select": "id,url,status,report,steps,created_at,unlocked_at,visitor_hash",
            },
        )
        rows = response.json()
        return rows[0] if rows else None

    async def recent_audits(self, visitor_hash: str, since: str) -> list[str]:
        """Start times of this visitor's running or finished checks since since (ISO time)."""
        response = await self._request(
            "GET",
            "audits",
            params={
                "visitor_hash": f"eq.{visitor_hash}",
                "created_at": f"gte.{since}",
                "status": "in.(running,done)",
                "select": "created_at",
                "order": "created_at.asc",
                "limit": "50",
            },
        )
        return [row["created_at"] for row in response.json()]

    async def recent_lead_count(self, email: str, since: str) -> int:
        """How many times this email asked for fixes since `since` (ISO time): the hourly limit."""
        response = await self._request(
            "GET",
            "leads",
            params={
                "email": f"eq.{email}",
                "created_at": f"gte.{since}",
                "select": "created_at",
                "limit": "20",
            },
        )
        return len(response.json())

    async def save_lead(self, *, email: str, audit_id: str, site_url: str, consent: str) -> None:
        """Keep an email given to unlock a report, with the consent text the visitor agreed to."""
        await self._request(
            "POST",
            "leads",
            json={"email": email, "audit_id": audit_id, "site_url": site_url, "consent": consent},
            headers={"Prefer": "return=minimal"},
        )
