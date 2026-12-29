"""Sends the fixes email through Resend (https://resend.com), a free-tier email service.

Why a service: emails sent straight from our server would land in spam. Resend sends from
readmysite.in after its DNS records prove we own the domain. The key lives only in .env /
the host's settings (RESEND_API_KEY), never in code.

What gets sent: the score, the top fixes, a private link to copy-ready fixes, a re-check link,
and the full report as a PDF. Email addresses never go into logs.
"""

from __future__ import annotations

import base64
import html
from dataclasses import dataclass

import httpx

RESEND_URL = "https://api.resend.com/emails"
TIMEOUT = 20.0  # seconds; the visitor is waiting for "Sent!"
TOP_FIXES = 3


class MailError(Exception):
    """The email could not be sent. The message is for logs and never contains the address."""


@dataclass(frozen=True)
class FixesEmail:
    subject: str
    html: str
    text: str


def _host(url: str) -> str:
    return url.split("://", 1)[-1].split("/", 1)[0].removeprefix("www.")


def build_fixes_email(result: dict, *, fixes_link: str, recheck_link: str) -> FixesEmail:
    """The email body for one finished report (with fixes)."""
    site = _host(result.get("final_url") or result.get("url") or "")
    score = result.get("score") or 0
    points_of = {i["id"]: i.get("points", 0) for i in result.get("issues") or []}
    fixes = [
        (fix["title"], sum(points_of.get(i, 0) for i in fix.get("issue_ids", [])))
        for fix in result.get("fixes") or []
    ]
    fixes.sort(key=lambda item: -item[1])
    top = fixes[:TOP_FIXES]
    more = len(fixes) - len(top)

    subject = f"Your ReadMySite fixes for {site} ({score}/100)"

    text_lines = [
        "Hi,",
        "",
        f"Here are your fixes for {site}. Your AI readiness score today: {score}/100.",
        "",
        "Your top fixes:",
        *[f"{n}. {title}" + (f" (+{pts})" if pts else "") for n, (title, pts) in enumerate(top, 1)],
    ]
    if more > 0:
        text_lines.append(f"...and {more} more in your fix pack.")
    text_lines += [
        "",
        f"Copy-ready fixes (private link, keep it to yourself): {fixes_link}",
        "The full report is attached as a PDF.",
        "",
        f"Made the changes? Check your site again for free: {recheck_link}",
        "",
        "Want us to apply the fixes for you? Just reply to this email.",
        "",
        "Chuda Mani Kakarla",
        "ReadMySite · readmysite.in",
        "",
        'You got this because you asked for your fixes on readmysite.in. Reply "stop" to '
        "unsubscribe.",
    ]

    e = html.escape
    items = "".join(
        f'<li style="margin:0 0 6px">{e(title)}'
        + (f' <span style="color:#14946F;font-weight:700">+{pts}</span>' if pts else "")
        + "</li>"
        for title, pts in top
    )
    more_line = (
        f'<p style="margin:-6px 0 0;color:#5a6678">…and {more} more in your fix pack.</p>'
        if more > 0
        else ""
    )
    body = f"""\
<div style="font-family:Arial,Helvetica,sans-serif;font-size:15px;line-height:1.6;
color:#1a2130;max-width:560px">
<p style="margin:0 0 4px;font-size:13px;font-weight:700">
Read<span style="color:#c8431a">MySite</span></p>
<p>Hi,</p>
<p>Here are your fixes for <b>{e(site)}</b>. Your AI readiness score today:
<b style="color:#c8431a">{score}/100</b>.</p>
<p style="margin-bottom:6px"><b>Your top fixes:</b></p>
<ol style="margin-top:0;padding-left:22px">{items}</ol>
{more_line}
<p style="margin:22px 0">
<a href="{e(fixes_link)}" style="display:inline-block;background:#c8431a;color:#ffffff;
font-weight:700;text-decoration:none;padding:12px 22px;border-radius:8px">
Open my copy-ready fixes</a>
</p>
<p style="font-size:13px;color:#5a6678">This link is private to you.
The full report is attached as a PDF for reading and sharing;
copy code from the link above, not from the PDF.</p>
<p>Made the changes? <a href="{e(recheck_link)}" style="color:#c8431a;font-weight:700">Check your
site again</a> (free).</p>
<p>Want us to apply the fixes for you? Just reply to this email.</p>
<p>Chuda Mani Kakarla<br>ReadMySite ·
<a href="https://www.readmysite.in" style="color:#c8431a">readmysite.in</a></p>
<p style="font-size:12px;color:#8a94a3">You got this because you asked for your fixes on
readmysite.in. Reply "stop" to unsubscribe.</p>
</div>"""
    return FixesEmail(subject=subject, html=body, text="\n".join(text_lines))


class Mailer:
    def __init__(
        self,
        api_key: str,
        sender: str,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self._api_key = api_key
        self.sender = sender
        self._transport = transport

    def __repr__(self) -> str:  # never show the key
        return f"Mailer(sender={self.sender!r})"

    async def send(self, *, to: str, email: FixesEmail, pdf_name: str, pdf_bytes: bytes) -> None:
        payload = {
            "from": self.sender,
            "to": [to],
            "subject": email.subject,
            "html": email.html,
            "text": email.text,
            "attachments": [
                {"filename": pdf_name, "content": base64.b64encode(pdf_bytes).decode()}
            ],
            # Lets mail apps show an "unsubscribe" button; a reply to this address is our "stop".
            "headers": {"List-Unsubscribe": "<mailto:hello@readmysite.in?subject=stop>"},
        }
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT, transport=self._transport) as client:
                response = await client.post(
                    RESEND_URL,
                    json=payload,
                    headers={"Authorization": f"Bearer {self._api_key}"},
                )
        except httpx.HTTPError as exc:
            raise MailError(f"could not reach the email service: {type(exc).__name__}") from exc
        if response.status_code >= 400:
            # Only the error's type (e.g. "validation_error"): Resend's message text can quote
            # the recipient's address, and emails never go into our logs.
            try:
                kind = str(response.json().get("name", "unknown"))[:60]
            except ValueError:
                kind = "unknown"
            raise MailError(f"email service said {response.status_code} ({kind})")
