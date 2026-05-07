import os
import smtplib
from email.message import EmailMessage
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")


def is_smtp_configured() -> bool:
    return all(
        [
            os.getenv("SMTP_HOST"),
            os.getenv("SMTP_USERNAME"),
            os.getenv("SMTP_PASSWORD"),
            os.getenv("SMTP_FROM_EMAIL"),
        ]
    )


def build_helpdesk_reply(ticket_number: str, reply_text: str) -> tuple[str, str]:
    subject = f"Update on your helpdesk ticket {ticket_number}"
    body = (
        f"Hello,\n\n"
        f"Here is an update on your IT helpdesk ticket {ticket_number}:\n\n"
        f"{reply_text}\n\n"
        f"If you still need help, please reply to this message or raise a follow-up ticket.\n\n"
        f"Regards,\n"
        f"IT Helpdesk"
    )
    return subject, body


def send_helpdesk_email(to_email: str, subject: str, body: str) -> None:
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_username = os.getenv("SMTP_USERNAME")
    smtp_password = os.getenv("SMTP_PASSWORD")
    smtp_from_email = os.getenv("SMTP_FROM_EMAIL")
    smtp_use_tls = os.getenv("SMTP_USE_TLS", "true").lower() == "true"

    if not is_smtp_configured():
        raise ValueError(
            "SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD, and SMTP_FROM_EMAIL must be set."
        )

    message = EmailMessage()
    message["From"] = smtp_from_email
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content(body)

    with smtplib.SMTP(smtp_host, smtp_port, timeout=30) as server:
        if smtp_use_tls:
            server.starttls()
        server.login(smtp_username, smtp_password)
        server.send_message(message)
