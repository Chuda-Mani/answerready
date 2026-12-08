"""Free checks per visitor per day (step 5d): protects the free AI quota from being used up.

- A visitor is their internet (IP) address, but the address itself is never stored: only a
  keyed hash (HMAC-SHA256 with a server secret). A plain hash could be reversed by hashing all
  ~4 billion IPv4 addresses; without the secret, nobody can.
- Only checks that are running or finished count. Checks that fail (typo, site down, site
  blocked us) are free: they don't use the AI.
- "Per day" = the last 24 hours. The message says when the next free check is available.
- The visitor's own computer (localhost) is never limited, so development stays easy.
"""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import math
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import Request

WINDOW = timedelta(hours=24)

# Used when VISITOR_HASH_SECRET isn't set (local development): hashes then change on every
# restart, which only matters for counting. Production sets a fixed secret.
_FALLBACK_SECRET = secrets.token_hex(32)


class LimitReached(Exception):
    def __init__(self, message: str, retry_after_seconds: int):
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


def visitor_ip(request: Request, trusted_proxy_hops: int) -> str:
    """The visitor's IP address.

    With no proxy in front (local development) it's the connection's address. Behind a
    hosting proxy, the proxy adds the real address to the END of X-Forwarded-For; anything
    earlier in that header was written by the visitor and could be faked, so it is ignored.
    """
    direct = request.client.host if request.client else ""
    if trusted_proxy_hops <= 0:
        return direct
    forwarded = [part.strip() for part in request.headers.get("x-forwarded-for", "").split(",")]
    forwarded = [part for part in forwarded if part]
    if len(forwarded) < trusted_proxy_hops:
        return direct
    return forwarded[-trusted_proxy_hops]


def is_local(ip: str) -> bool:
    try:
        return ipaddress.ip_address(ip).is_loopback
    except ValueError:
        return False


def visitor_hash(ip: str, secret: str) -> str:
    key = (secret or _FALLBACK_SECRET).encode()
    return hmac.new(key, ip.encode(), hashlib.sha256).hexdigest()[:32]


def check_allowed(recent_starts: list[datetime], limit: int, now: datetime | None = None) -> None:
    """Raise LimitReached if `recent_starts` (this visitor's counted checks in the last 24
    hours) already uses up the limit. limit 0 = no limit."""
    if limit <= 0 or len(recent_starts) < limit:
        return
    now = now or datetime.now(UTC)
    # The next check frees up when the oldest of the counted ones is 24 hours old.
    counted = sorted(recent_starts)[-limit:]
    frees_up = counted[0] + WINDOW
    seconds = max(60, math.ceil((frees_up - now).total_seconds()))
    raise LimitReached(
        f"You've used your {limit} free checks for today. "
        f"You can run another {_in_about(seconds)}.",
        retry_after_seconds=seconds,
    )


def _in_about(seconds: int) -> str:
    if seconds < 55 * 60:
        minutes = max(1, round(seconds / 60))
        return f"in about {minutes} minute{'s' if minutes != 1 else ''}"
    hours = round(seconds / 3600)
    return f"in about {hours} hour{'s' if hours != 1 else ''}"
