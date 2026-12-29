"""Emails given to get a report's fixes ("leads").

The consent sentence lives here, in one place: the website shows exactly this text and the
database stores exactly this text with each email, so we can always show what a person agreed to.
It promises nothing we don't do: we send the fixes email the visitor asked for (app/mailer.py),
and every email, automatic or by hand, honours "stop".
"""

from __future__ import annotations

import re

CONSENT_TEXT = (
    "I agree that ReadMySite may email me about my report and send AI-visibility tips. "
    'ReadMySite never sells my email, and I can reply "stop" anytime to unsubscribe.'
)

MAX_EMAIL_LENGTH = 254  # the internet standard's limit for an address

# name@domain.tld: letters, digits and . _ % + ' - before the @; a real-looking domain after it.
EMAIL = re.compile(
    r"(?P<local>[A-Za-z0-9._%+'-]{1,64})@"
    r"(?P<domain>(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,24})"
)

# Domains that can't belong to a real business contact: examples and throwaway inboxes.
FAKE_DOMAINS = frozenset(
    {
        "example.com",
        "example.org",
        "example.net",
        "test.com",
        "test.test",
        "mailinator.com",
        "guerrillamail.com",
        "sharklasers.com",
        "10minutemail.com",
        "temp-mail.org",
        "tempmail.com",
        "yopmail.com",
        "trashmail.com",
        "getnada.com",
        "dispostable.com",
        "maildrop.cc",
        "throwawaymail.com",
        "fakeinbox.com",
    }
)


class BadEmail(ValueError):
    """The email can't be used; the message is safe to show to the visitor."""


def clean_email(raw: str) -> str:
    """A tidy email address (spaces removed, domain in lower case), or BadEmail."""
    email = raw.strip()
    match = EMAIL.fullmatch(email) if len(email) <= MAX_EMAIL_LENGTH else None
    if match is None:
        raise BadEmail("Please enter a valid email address, like you@yourbusiness.com.")
    local, domain = match["local"], match["domain"].lower()
    if local.startswith(".") or local.endswith(".") or ".." in local:
        raise BadEmail("Please enter a valid email address, like you@yourbusiness.com.")
    if domain in FAKE_DOMAINS:
        raise BadEmail("Please use an email address you really use.")
    return f"{local}@{domain}"
