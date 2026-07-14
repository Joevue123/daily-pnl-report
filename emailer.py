"""SMTP sender with a PDF attachment — same SMTP env var convention as
live_spx_scanner.py's _send_email (EMAIL_FROM/EMAIL_PASSWORD/EMAIL_TO), but
this one supports an attachment since a PDF report is the whole point.
"""
import os
import smtplib
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

EMAIL_FROM = os.getenv("EMAIL_FROM", "")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD", "")
EMAIL_TO = os.getenv("EMAIL_TO", "")
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))


def send_report_email(subject: str, body_text: str, pdf_bytes: bytes, pdf_filename: str) -> bool:
    if not EMAIL_FROM or not EMAIL_PASSWORD or not EMAIL_TO:
        print("Email not configured (EMAIL_FROM/EMAIL_PASSWORD/EMAIL_TO) — skipping send.")
        return False

    msg = MIMEMultipart()
    msg["Subject"] = subject
    msg["From"] = EMAIL_FROM
    msg["To"] = EMAIL_TO
    msg.attach(MIMEText(body_text))

    attachment = MIMEApplication(pdf_bytes, _subtype="pdf")
    attachment.add_header("Content-Disposition", "attachment", filename=pdf_filename)
    msg.attach(attachment)

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
        server.starttls()
        server.login(EMAIL_FROM, EMAIL_PASSWORD)
        server.send_message(msg)

    return True
