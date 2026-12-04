"""Plain-text email over SMTP. Called from BackgroundTasks, so it never slows or changes a response."""
import logging
import smtplib
import ssl
from email.message import EmailMessage

from .config import settings

log = logging.getLogger(__name__)


def send(to: str, subject: str, body: str) -> None:
    # Bodies are fixed templates plus our own links: never user-supplied text (no phishing via our mail).
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = settings.mail_from, to, subject
    msg.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as s:
            if settings.smtp_starttls:
                s.starttls(context=ssl.create_default_context())
            if settings.smtp_user:
                s.login(settings.smtp_user, settings.smtp_password)
            s.send_message(msg)
    except (smtplib.SMTPException, OSError):
        log.exception("sending email failed (subject=%r)", subject)


def verify_email(to: str, token: str) -> None:
    send(to, "Confirm your Lumen email", (
        "Confirm your email to finish creating your Lumen account:\n\n"
        f"{settings.app_base_url}/verify-email#token={token}\n\n"
        f"The link works once and expires in {settings.verify_link_ttl_s // 3600} hours. "
        "If you did not sign up, ignore this email."
    ))


def account_exists(to: str) -> None:
    send(to, "You already have a Lumen account", (
        "Someone tried to create a Lumen account with this email, but you already have one.\n\n"
        f"Sign in: {settings.app_base_url}/login\n"
        f"Forgot your password? {settings.app_base_url}/forgot-password\n\n"
        "If this was not you, ignore this email. Your account is unchanged."
    ))


def reset_password(to: str, token: str) -> None:
    send(to, "Reset your Lumen password", (
        "Use this link to choose a new password:\n\n"
        f"{settings.app_base_url}/reset-password#token={token}\n\n"
        f"The link works once and expires in {settings.reset_link_ttl_s // 60} minutes. "
        "Resetting signs you out everywhere. If you did not ask for this, ignore this email."
    ))
