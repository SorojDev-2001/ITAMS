import logging
import smtplib
from email.message import EmailMessage
from flask import current_app

logger = logging.getLogger(__name__)


def send_email(to_emails, subject: str, body: str) -> bool:
    """Send a plain-text email using SMTP settings from app config."""
    host = current_app.config.get("SMTP_HOST")
    if not host:
        logger.info("SMTP_HOST not configured; skipping email '%s'", subject)
        return False

    recipients = [e for e in (to_emails or []) if e]
    if not recipients:
        return False

    port = current_app.config.get("SMTP_PORT", 587)
    user = current_app.config.get("SMTP_USER", "")
    password = current_app.config.get("SMTP_PASSWORD", "")

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = user or "noreply@itams.local"
    msg["To"] = ", ".join(recipients)
    msg.set_content(body)

    try:
        with smtplib.SMTP(host, port, timeout=10) as server:
            server.starttls()
            if user and password:
                server.login(user, password)
            server.send_message(msg)
        return True
    except Exception as exc:
        logger.warning("Failed to send email '%s': %s", subject, exc)
        return False
