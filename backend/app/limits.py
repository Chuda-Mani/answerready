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


# Used when we're behind proxies but can't find a trustworthy address: never "local", and
# never an address the visitor wrote, so it can't be used to dodge the limit.
UNKNOWN_VISITOR = "unknown"


def visitor_ip(request: Request, trusted_proxy_hops: int, client_ip_header: str = "") -> str:
    """The visitor's IP address.

    1. client_ip_header (e.g. "cf-connecting-ip"): a header the host's edge network sets
       itself, overwriting anything the visitor sent. The most reliable source when present.
    2. trusted_proxy_hops: each proxy adds the address it received from to the END of
       X-Forwarded-For, so the visitor is that many entries from the end. Anything earlier
       was written by the visitor and could be faked, so it is ignored.
    3. No proxies (local development): the connection's own address.
    """
    if client_ip_header:
        value = request.headers.get(client_ip_header, "").strip()
        if _is_ip(value):
            return value
    if trusted_proxy_hops <= 0:
        return request.client.host if request.client else UNKNOWN_VISITOR
    forwarded = [part.strip() for part in request.headers.get("x-forwarded-for", "").split(",")]
    forwarded = [part for part in forwarded if part]
    if len(forwarded) < trusted_proxy_hops or not _is_ip(forwarded[-trusted_proxy_hops]):
        return UNKNOWN_VISITOR
    return forwarded[-trusted_proxy_hops]


def _is_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return False
    return True


def is_local(ip: str) -> bool:
    try:
        return ipaddress.ip_address(ip).is_loopback
    except ValueError:
        return False


def visitor_hash(ip: str, secret: str) -> str:
    key = (secret or _FALLBACK_SECRET).encode()
    return hmac.new(key, ip.encode(), hashlib.sha256).hexdigest()[:32]


MIN_OWNER_PASS_LENGTH = 24  # a short pass could be guessed: then the feature stays off
OWNER_PASS_HEADER = "x-owner-pass"


def is_owner(given: str, owner_pass: str) -> bool:
    """Does the request carry the owner's pass? Compared in constant time, so the answer's
    speed gives no hints. Off when no (or a too-short) pass is set."""
    if len(owner_pass) < MIN_OWNER_PASS_LENGTH or not given:
        return False
    return hmac.compare_digest(given.encode(), owner_pass.encode())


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
