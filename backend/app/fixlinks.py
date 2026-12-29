"""Private fixes links: /fixes/<check id>?t=<signature>.

The fixes for a report are never shown on the public report page. They are emailed, and the
email holds a link to a page with copy buttons. The link carries a signature that only our server
can make (an HMAC of the check id with FIX_LINK_SECRET), so knowing a report's id is not enough
to see its fixes, and nothing extra has to be stored in the database.
"""

from __future__ import annotations

import hashlib
import hmac
from urllib.parse import quote

SIGNATURE_LENGTH = 32  # hex characters (128 bits): far too many to guess


def sign(secret: str, check_id: str) -> str:
    digest = hmac.new(secret.encode(), check_id.encode(), hashlib.sha256).hexdigest()
    return digest[:SIGNATURE_LENGTH]


def is_valid(secret: str, check_id: str, signature: str) -> bool:
    """True only for the signature our server made for this check (timing-safe compare)."""
    if not secret or len(signature) != SIGNATURE_LENGTH:
        return False
    return hmac.compare_digest(sign(secret, check_id), signature)


def fixes_url(site_url: str, secret: str, check_id: str) -> str:
    return f"{site_url}/fixes/{quote(check_id)}?t={sign(secret, check_id)}"


def pdf_url(site_url: str, secret: str, check_id: str) -> str:
    """The PDF report, served through our own website (no email attachment)."""
    return f"{site_url}/fixes/{quote(check_id)}/report.pdf?t={sign(secret, check_id)}"
