"""Email sending — STUB.

No email provider is connected yet. Password-reset tokens are created and
stored (hashed), but the email itself is not sent until a real provider
(SMTP, Resend, SendGrid, ...) is configured via environment variables.
The token is deliberately NOT logged.
"""
import logging

logger = logging.getLogger(__name__)


def send_password_reset_email(email, reset_token):
    """TODO: connect a real email provider and send the reset link.

    The link should point to the frontend reset page with `reset_token` as a
    query parameter. Until then this only records that a reset was requested.
    """
    logger.info("Password reset requested for %s (email stub: not sent)", email)
    return False
