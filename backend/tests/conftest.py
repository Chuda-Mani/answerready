import pytest


@pytest.fixture
def anyio_backend():
    """Run tests marked @pytest.mark.anyio with asyncio, Python's built-in async engine."""
    return "asyncio"


@pytest.fixture(autouse=True)
def no_real_emails(monkeypatch):
    """Tests must never send real email, whatever keys are in .env. Without a Resend key the
    app has no mailer (fixes requests answer 503), and tests that need one pass a fake.
    (A test once sent real emails to a made-up address after the real key was added.)"""
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
