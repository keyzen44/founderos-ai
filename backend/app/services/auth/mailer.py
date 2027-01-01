"""Password-reset email over SMTP. Sent only when SMTP_HOST is configured."""

import logging
import smtplib
import ssl
from email.message import EmailMessage

from app.config import settings

log = logging.getLogger("founderos.mailer")
TIMEOUT_SECONDS = 15


def reset_link(token: str) -> str:
    return f"{settings.frontend_origin.rstrip('/')}/reset-password?token={token}"


def build_reset_email(to_email: str, link: str) -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = "Reset your FounderOS AI password"
    msg["From"] = settings.smtp_from or settings.smtp_user
    msg["To"] = to_email
    msg.set_content(
        "Someone asked to reset the password for your FounderOS AI account.\n\n"
        f"Open this link to choose a new password. It works once and expires in {settings.password_reset_minutes} minutes:\n\n"
        f"{link}\n\n"
        "If you did not ask for this, you can ignore this email. Your password stays the same.\n"
    )
    return msg


def send_reset_email(to_email: str, token: str) -> None:
    """Deliver the reset link. Failures are logged without the token, so the request still looks the same to the caller."""
    if not settings.smtp_host:
        return
    if not (settings.smtp_from or settings.smtp_user):
        log.error("password reset email not sent: SMTP_FROM or SMTP_USER must be set")
        return
    message = build_reset_email(to_email, reset_link(token))
    try:
        context = ssl.create_default_context()
        if settings.smtp_port == 465:
            server: smtplib.SMTP = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=TIMEOUT_SECONDS, context=context)
        else:
            server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=TIMEOUT_SECONDS)
        with server:
            if settings.smtp_port != 465:
                server.starttls(context=context)
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(message)
    except (smtplib.SMTPException, OSError):
        log.error("password reset email could not be sent (SMTP %s:%s)", settings.smtp_host, settings.smtp_port)
