"""FastAPI application entry point.

Run locally (from the backend/ folder):
    uvicorn app.main:app --reload
Then open http://127.0.0.1:8000/docs to try the API in the browser.
"""

import logging
import re
from functools import partial
from typing import Annotated, Literal

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.ai.client import AIClient
from app.audit import run_audit
from app.config import Settings, get_settings
from app.db import DatabaseError, ReportDB
from app.fetcher import BlockedURLError, normalize_url
from app.fixlinks import fixes_url, pdf_url
from app.fixlinks import is_valid as fix_link_is_valid
from app.jobs import EMAILS_PER_HOUR, AuditRunner, Job, JobStore, run_job
from app.leads import BadEmail, clean_email
from app.limits import (
    OWNER_PASS_HEADER,
    LimitReached,
    check_allowed,
    is_local,
    is_owner,
    visitor_hash,
    visitor_ip,
)
from app.mailer import Mailer, MailError, build_fixes_email
from app.report_pdf import build_report_pdf

app = FastAPI(
    title="ReadMySite API",
    version="0.1.0",
    description="Checks how ready a website is for AI answer engines.",
)

# CORS: browsers only let websites on this list call the API. Only our own website,
# plus the website running on this computer during development (localhost or 127.0.0.1,
# any port: Next.js moves to 3001 if 3000 is busy). Public websites can never use those.
LOCAL_DEV_ORIGINS = r"http://(localhost|127\.0\.0\.1)(:\d+)?"
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(get_settings().allowed_origins),
    allow_origin_regex=LOCAL_DEV_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-Owner-Pass"],
)

# Saves checks to Supabase when SUPABASE_URL and SUPABASE_KEY are set; memory only otherwise.
job_store = JobStore(db=ReportDB.from_settings(get_settings()))

# Uvicorn's own logger, so INFO messages show in the host's logs.
logger = logging.getLogger("uvicorn.error")

JOB_ID = re.compile(r"[0-9a-f]{32}")  # what store.create makes; anything else can't exist


def get_job_store() -> JobStore:
    return job_store


def get_audit_runner() -> AuditRunner:
    """The function that runs an audit, with AI if a key is set up. Tests swap in a fake."""
    ai = AIClient.from_env()
    return partial(run_audit, ai=ai if ai.configured else None)


def get_mailer() -> Mailer | None:
    """Sends the fixes email, or None if email isn't set up. Tests swap in a fake."""
    settings = get_settings()
    if not settings.can_email_fixes:
        return None
    return Mailer(settings.resend_api_key, settings.mail_from)


# "Ask FastAPI for this": lets tests swap in a fake store or runner.
Store = Annotated[JobStore, Depends(get_job_store)]
Runner = Annotated[AuditRunner, Depends(get_audit_runner)]
Config = Annotated[Settings, Depends(get_settings)]
MailerDep = Annotated[Mailer | None, Depends(get_mailer)]


class AuditRequest(BaseModel):
    url: str = Field(
        min_length=1, max_length=2000, description="Website address", examples=["example.com"]
    )
    site_type: Literal["auto", "business", "personal"] = Field(
        "auto", description="auto = decided by our rules; or check as a business / personal site"
    )


@app.get("/health")
def health() -> dict[str, str]:
    """Tell the hosting platform (and us) that the server is up."""
    return {"status": "ok"}


@app.post("/api/audits", status_code=202)
async def start_audit(
    request: AuditRequest,
    background_tasks: BackgroundTasks,
    store: Store,
    runner: Runner,
    settings: Config,
    http_request: Request,
) -> dict:
    """Start checking a website. Answers at once with a job id; poll GET /api/audits/{id}.
    Each visitor gets a few free checks per 24 hours (429 with a friendly message after)."""
    try:
        url = normalize_url(request.url)
    except BlockedURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    ip = visitor_ip(http_request, settings.trusted_proxy_hops, settings.client_ip_header)
    visitor = visitor_hash(ip, settings.visitor_hash_secret)
    if settings.debug_client_ip:  # switched on only briefly, to verify a new deploy
        logger.info(
            "client-ip check: connection=%s x-forwarded-for=%r cf-connecting-ip=%r "
            "true-client-ip=%r x-real-ip=%r chosen=%s",
            http_request.client.host if http_request.client else None,
            http_request.headers.get("x-forwarded-for"),
            http_request.headers.get("cf-connecting-ip"),
            http_request.headers.get("true-client-ip"),
            http_request.headers.get("x-real-ip"),
            ip,
        )
    # Never limit the developer's own computer, but only when there's no proxy in front: on
    # the host, every request reaches the app through a local relay and looks "local".
    behind_proxy = settings.trusted_proxy_hops > 0 or bool(settings.client_ip_header)
    owner = is_owner(http_request.headers.get(OWNER_PASS_HEADER, ""), settings.owner_pass)
    if not owner and (behind_proxy or not is_local(ip)):
        try:
            check_allowed(await store.recent_starts(visitor), settings.free_checks_per_day)
        except LimitReached as exc:
            raise HTTPException(
                status_code=429,
                detail=str(exc),
                headers={"Retry-After": str(exc.retry_after_seconds)},
            ) from exc

    job = store.create(url, visitor_hash=visitor)
    await store.save(job)
    if request.site_type != "auto":  # the visitor asked for a check as a chosen type
        runner = partial(runner, site_type=request.site_type)
    background_tasks.add_task(run_job, job, runner, store)
    return job.to_dict()


class UnlockRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320, examples=["you@yourbusiness.com"])
    consent: bool = Field(description="The visitor ticked the consent box")


async def find_job(job_id: str, store: JobStore) -> Job:
    """The check with this id (memory, then database), or a friendly 404 / 503."""
    job = None
    if JOB_ID.fullmatch(job_id):
        try:
            job = await store.find(job_id)
        except DatabaseError as exc:
            raise HTTPException(
                status_code=503, detail="We couldn't load this report right now. Please try again."
            ) from exc
    if job is None:
        raise HTTPException(status_code=404, detail="No check found with that id.")
    return job


@app.get("/api/audits/{job_id}")
async def get_audit(job_id: str, store: Store) -> dict:
    """Progress of a check, and the report once it's finished (also days later).
    Fix code is left out until the report is unlocked with an email."""
    return (await find_job(job_id, store)).to_dict()


@app.post("/api/audits/{job_id}/unlock")
async def unlock_audit(
    job_id: str, request: UnlockRequest, store: Store, settings: Config, mailer: MailerDep
) -> dict:
    """Email a report's fixes: a PDF report plus a private link to copy-ready fixes.
    The email is kept as a lead (with the consent text). The fixes are never sent back here:
    they only reach whoever owns the inbox."""
    job = await find_job(job_id, store)
    if job.status != "done" or not job.has_fixes:
        raise HTTPException(status_code=409, detail="This report has no fixes to send.")
    if not request.consent:
        raise HTTPException(status_code=400, detail="Please tick the box to agree, then continue.")
    try:
        email = clean_email(request.email)
    except BadEmail as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if mailer is None:
        raise HTTPException(
            status_code=503,
            detail="We can't send emails just now. Please try again later.",
        )
    if await store.recent_fix_requests(email) >= EMAILS_PER_HOUR:
        raise HTTPException(
            status_code=429,
            detail="We've already sent fixes to this email a few times in the last hour. "
            "Please check your inbox (and spam folder), or try again in an hour.",
        )

    await store.unlock(job, email)  # counts toward the hourly limit even if sending fails
    secret = settings.fix_link_secret
    letter = build_fixes_email(
        job.to_dict(full=True)["result"],
        fixes_link=fixes_url(settings.site_url, secret, job.id),
        pdf_link=pdf_url(settings.site_url, secret, job.id),
        recheck_link=f"{settings.site_url}/#check",
    )
    try:
        await mailer.send(to=email, email=letter)
    except MailError as exc:
        logger.warning("Could not email fixes for check %s: %s", job.id, exc)
        raise HTTPException(
            status_code=502,
            detail="We couldn't send the email just now. Please try again in a few minutes.",
        ) from exc
    return {**job.to_dict(), "fixes_emailed": True}


async def _job_with_fixes(job_id: str, token: str, store: JobStore, settings: Settings) -> Job:
    """The finished report behind a private fixes link. A wrong or missing signature gets the
    same 404 as an unknown report, so it reveals nothing."""
    if not fix_link_is_valid(settings.fix_link_secret, job_id, token):
        raise HTTPException(status_code=404, detail="This fixes link isn't valid.")
    job = await find_job(job_id, store)
    if job.status != "done" or not job.has_fixes:
        raise HTTPException(status_code=404, detail="This fixes link isn't valid.")
    return job


@app.get("/api/fixes/{job_id}")
async def get_fixes(job_id: str, store: Store, settings: Config, t: str = "") -> dict:
    """The report with its fix code, for the private link in the fixes email."""
    return (await _job_with_fixes(job_id, t, store, settings)).to_dict(with_fixes=True)


@app.get("/api/fixes/{job_id}/report.pdf")
async def get_fixes_pdf(job_id: str, store: Store, settings: Config, t: str = "") -> Response:
    """The full report as a PDF, for the download link in the fixes email."""
    job = await _job_with_fixes(job_id, t, store, settings)
    pdf = build_report_pdf(
        job.to_dict(full=True)["result"],
        created_at=job.created_at,
        fixes_link=fixes_url(settings.site_url, settings.fix_link_secret, job.id),
    )
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{_pdf_name(job.url)}"',
            "Cache-Control": "private, no-store",
            "X-Robots-Tag": "noindex",
        },
    )


def _pdf_name(url: str) -> str:
    host = re.sub(r"[^a-z0-9.-]", "", url.split("://", 1)[-1].split("/", 1)[0].lower())
    return f"ReadMySite-report-{host.removeprefix('www.') or 'site'}.pdf"
