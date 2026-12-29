"""Sends the fixes email through Resend (https://resend.com), a free-tier email service.

Why a service: emails sent straight from our server would land in spam. Resend sends from
readmysite.in after its DNS records prove we own the domain. The key lives only in .env /
the host's settings (RESEND_API_KEY), never in code.

What gets sent: the score, the top fixes, a private link to copy-ready fixes, a link to the
full report as a PDF, a re-check link and the owner's signature. Email addresses never go into logs.
"""

from __future__ import annotations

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


# The same signature as the owner's own emails (docs/email-signature.html): logo, name,
# orange rule, brand line and a "check your website" button. Tables and inline styles,
# because email apps ignore most CSS.
SIGNATURE_HTML = """\
<table cellpadding="0" cellspacing="0" border="0" role="presentation"
style="font-family:Arial,Helvetica,sans-serif;color:#1A2130;border-collapse:collapse;margin-top:8px">
<tr>
<td style="padding:0 16px 0 0;vertical-align:middle">
<a href="https://www.readmysite.in" style="text-decoration:none">
<img src="https://www.readmysite.in/email/logo-64.png" width="64" height="64" alt="ReadMySite"
style="display:block;border:0;width:64px;height:64px"></a></td>
<td style="padding:2px 0 2px 16px;border-left:3px solid #C8431A;vertical-align:middle">
<div style="font-size:17px;font-weight:bold;color:#0B1017;line-height:22px">Chuda Mani Kakarla</div>
<div style="font-size:13px;font-weight:bold;color:#0B1017;line-height:18px;padding-top:2px">
Founder, Read<span style="color:#C8431A">MySite</span></div>
<div style="font-size:12px;color:#4A5566;line-height:18px;padding-top:8px">
<a href="mailto:hello@readmysite.in" style="color:#4A5566;text-decoration:none">
hello@readmysite.in</a>
&nbsp;<span style="color:#C8431A">|</span>&nbsp;
<a href="https://www.readmysite.in" style="color:#4A5566;text-decoration:none">www.readmysite.in</a>
</div>
<div style="font-size:12px;color:#0B1017;line-height:18px;padding-top:4px"><b>Be the answer.</b>
<span style="color:#4A5566;font-style:italic">See your site the way AI reads it.</span></div>
</td></tr>
<tr><td colspan="2" style="padding-top:14px">
<a href="https://www.readmysite.in" style="display:inline-block;background-color:#C8431A;
color:#FFFFFF;font-size:12px;font-weight:bold;text-decoration:none;padding:8px 16px;
border-radius:6px">Check your website free &rarr;</a></td></tr>
</table>"""


def build_fixes_email(
    result: dict, *, fixes_link: str, pdf_link: str, recheck_link: str
) -> FixesEmail:
    """The email body for one finished report (with fixes). No attachment: a PDF from a new
    sender makes Gmail show a warning, so the PDF is a download link on our own site."""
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
        f"Full report as a PDF: {pdf_link}",
        "",
        f"Made the changes? Check your site again for free: {recheck_link}",
        "",
        "Want us to apply the fixes for you? Just reply to this email.",
        "",
        "--",
        "Chuda Mani Kakarla",
        "Founder, ReadMySite",
        "hello@readmysite.in | www.readmysite.in",
        "Be the answer. See your site the way AI reads it.",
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
<p>Hi,</p>
<p>Here are your fixes for <b>{e(site)}</b>. Your AI readiness score today:
<b style="color:#c8431a">{score}/100</b>.</p>
<p style="margin-bottom:6px"><b>Your top fixes:</b></p>
<ol style="margin-top:0;padding-left:22px">{items}</ol>
{more_line}
<p style="margin:22px 0 10px">
<a href="{e(fixes_link)}" style="display:inline-block;background:#c8431a;color:#ffffff;
font-weight:700;text-decoration:none;padding:12px 22px;border-radius:8px">
Open my copy-ready fixes</a>
</p>
<p style="margin:0 0 18px"><a href="{e(pdf_link)}" style="color:#c8431a;font-weight:700">
Download the full report (PDF)</a></p>
<p style="font-size:13px;color:#5a6678">These links are private to you. Copy code from the
fixes page, not from the PDF: copying from a PDF can change quotes and line breaks.</p>
<p>Made the changes? <a href="{e(recheck_link)}" style="color:#c8431a;font-weight:700">Check your
site again</a> (free).</p>
<p>Want us to apply the fixes for you? Just reply to this email.</p>
{SIGNATURE_HTML}
<p style="font-size:12px;color:#8a94a3;margin-top:18px">You got this because you asked for your
fixes on readmysite.in. Reply "stop" to unsubscribe.</p>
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

    async def send(self, *, to: str, email: FixesEmail) -> None:
        payload = {
            "from": self.sender,
            "to": [to],
            "subject": email.subject,
            "html": email.html,
            "text": email.text,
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
