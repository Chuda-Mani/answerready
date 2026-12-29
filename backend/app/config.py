"""Settings from environment variables, filled from the .env file in the project root.

Secret keys live ONLY in .env (never committed) or in the hosting platform's settings.
Nothing in this project prints them.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]  # answerready/
load_dotenv(PROJECT_ROOT / ".env", override=False)  # real environment variables win

DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"  # open-weight (Apache 2.0); Llama 3.3 was retired
DEFAULT_OPENROUTER_MODEL = "openrouter/free"  # OpenRouter picks an available free model
DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434/v1"
DEFAULT_ALLOWED_ORIGINS = "http://localhost:3000"  # the website on my laptop
DEFAULT_FREE_CHECKS_PER_DAY = 3  # protects the free AI quota
DEFAULT_MAIL_FROM = "ReadMySite <hello@readmysite.in>"
DEFAULT_SITE_URL = "https://www.readmysite.in"
MIN_SECRET_LENGTH = 32  # a shorter link secret could be guessed, so it counts as not set


@dataclass(frozen=True)
class Settings:
    groq_api_key: str = ""
    groq_model: str = DEFAULT_GROQ_MODEL
    openrouter_api_key: str = ""
    openrouter_model: str = DEFAULT_OPENROUTER_MODEL
    ollama_model: str = ""  # empty = don't use Ollama
    ollama_base_url: str = DEFAULT_OLLAMA_BASE_URL
    # Websites allowed to call this API from a browser (CORS). Comma-separated in .env.
    allowed_origins: tuple[str, ...] = (DEFAULT_ALLOWED_ORIGINS,)
    # Supabase database (saved reports, emails). Empty = reports are kept in memory only.
    supabase_url: str = ""
    supabase_key: str = ""
    # Daily limit (step 5d): new checks per visitor per 24 hours; 0 = no limit.
    free_checks_per_day: int = DEFAULT_FREE_CHECKS_PER_DAY
    # Secret mixed into visitor hashes so they can't be turned back into IP addresses.
    visitor_hash_secret: str = ""
    # How many proxies in front of the backend add to X-Forwarded-For (0 = none, e.g. local).
    trusted_proxy_hops: int = 0
    # A header the host's edge network sets to the visitor's address (e.g. cf-connecting-ip).
    client_ip_header: str = ""
    # Owner pass: checks sent with this secret skip the daily limit (the owner's outreach).
    # Empty or shorter than MIN_OWNER_PASS_LENGTH = switched off.
    owner_pass: str = ""
    # Deploy check only: log how the visitor address was worked out (DEBUG_CLIENT_IP=1).
    debug_client_ip: bool = False
    # Emailing fixes (Resend). Empty key = emails can't be sent, so fixes can't be requested.
    resend_api_key: str = ""
    mail_from: str = DEFAULT_MAIL_FROM
    # Secret that signs the private fixes links (/fixes/<id>?t=...). Empty = feature off.
    fix_link_secret: str = ""
    # The public website, for links inside emails.
    site_url: str = DEFAULT_SITE_URL

    @property
    def can_email_fixes(self) -> bool:
        return bool(self.resend_api_key) and len(self.fix_link_secret) >= MIN_SECRET_LENGTH

    def __repr__(self) -> str:  # never show keys, even when debugging
        return (
            f"Settings(groq={'set' if self.groq_api_key else 'not set'}, "
            f"openrouter={'set' if self.openrouter_api_key else 'not set'}, "
            f"ollama_model={self.ollama_model!r}, "
            f"database={'set' if self.supabase_url and self.supabase_key else 'not set'}, "
            f"email={'set' if self.can_email_fixes else 'not set'})"
        )


def _env(name: str, default: str = "") -> str:
    value = os.environ.get(name, "").strip()
    # Treat the placeholder values from .env.example as "not set".
    if not value or value.startswith("your-"):
        return default
    return value


def _env_int(name: str, default: int) -> int:
    try:
        return max(0, int(_env(name, str(default))))
    except ValueError:
        return default


def get_settings() -> Settings:
    return Settings(
        groq_api_key=_env("GROQ_API_KEY"),
        groq_model=_env("GROQ_MODEL", DEFAULT_GROQ_MODEL),
        openrouter_api_key=_env("OPENROUTER_API_KEY"),
        openrouter_model=_env("OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODEL),
        ollama_model=_env("OLLAMA_MODEL"),
        ollama_base_url=_env("OLLAMA_BASE_URL", DEFAULT_OLLAMA_BASE_URL),
        allowed_origins=tuple(
            origin.strip().rstrip("/")
            for origin in _env("ALLOWED_ORIGINS", DEFAULT_ALLOWED_ORIGINS).split(",")
            if origin.strip()
        ),
        supabase_url=_env("SUPABASE_URL").rstrip("/"),
        supabase_key=_env("SUPABASE_KEY"),
        free_checks_per_day=_env_int("FREE_CHECKS_PER_DAY", DEFAULT_FREE_CHECKS_PER_DAY),
        visitor_hash_secret=_env("VISITOR_HASH_SECRET"),
        trusted_proxy_hops=_env_int("TRUSTED_PROXY_HOPS", 0),
        client_ip_header=_env("CLIENT_IP_HEADER").lower(),
        debug_client_ip=_env("DEBUG_CLIENT_IP") == "1",
        owner_pass=_env("OWNER_PASS"),
        resend_api_key=_env("RESEND_API_KEY"),
        mail_from=_env("MAIL_FROM", DEFAULT_MAIL_FROM),
        fix_link_secret=_env("FIX_LINK_SECRET"),
        site_url=_env("SITE_URL", DEFAULT_SITE_URL).rstrip("/"),
    )
