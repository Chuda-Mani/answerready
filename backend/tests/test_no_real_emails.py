"""Guard: tests never get a real email sender, even when .env holds a real Resend key."""

import os

from app.main import get_mailer


def test_tests_cannot_send_real_emails():
    assert os.environ.get("RESEND_API_KEY") is None
    assert get_mailer() is None
