"""Outgoing email (password resets). Plain SMTP from the standard library, so any
provider works (Amazon SES, Zoho, Gmail Workspace, Brevo). With no SMTP_HOST set,
nothing is sent and a line is logged without the message body, which may hold a
reset link.

Tests replace `transport` to capture messages.
"""

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

logger = logging.getLogger("gymflow.mail")


def _smtp_send(message: EmailMessage) -> None:
    s = get_settings()
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as smtp:
        if s.smtp_starttls:
            smtp.starttls()
        if s.smtp_user:
            smtp.login(s.smtp_user, s.smtp_password)
        smtp.send_message(message)


transport = _smtp_send


def send(to: str, subject: str, body: str) -> bool:
    s = get_settings()
    if not s.smtp_host and transport is _smtp_send:
        logger.warning('{"event":"email_not_sent","reason":"SMTP_HOST not set","subject":"%s"}', subject)
        return False
    message = EmailMessage()
    message["From"] = s.smtp_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    try:
        transport(message)
        return True
    except (OSError, smtplib.SMTPException):
        logger.exception('{"event":"email_failed","subject":"%s"}', subject)
        return False
