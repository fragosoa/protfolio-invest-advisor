"""SMTP email notifier.

Configure via environment variables (or .env file):

    SMTP_HOST=smtp.gmail.com
    SMTP_PORT=587
    SMTP_USER=your@gmail.com
    SMTP_PASS=your-app-password      # Gmail: create an App Password
    NOTIFY_TO=fragosoadolfo1@gmail.com

Gmail setup:
1. Enable 2-factor authentication on your Google account
2. Go to: myaccount.google.com/apppasswords
3. Create a new App Password, copy the 16-character code
4. Set SMTP_PASS=<that code> in your .env file

Usage:
    from notifier.email_sender import send_analysis
    send_analysis(html_body, csv_path, "2026-05-25")
"""

from __future__ import annotations
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text      import MIMEText
from email.mime.base      import MIMEBase
from email                import encoders
from pathlib              import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "YOUR-GMAIL@gmail.com")
SMTP_PASS = os.getenv("SMTP_PASS", "YOUR-APP-PASSWORD")
NOTIFY_TO = os.getenv("NOTIFY_TO", "fragosoadolfo1@gmail.com")

_CONFIGURED = not (
    SMTP_USER.startswith("YOUR-") or SMTP_PASS.startswith("YOUR-")
)


def send_analysis(
    html_body: str,
    csv_path: Path | str | None = None,
    date_str: str = "",
) -> bool:
    """
    Send the portfolio analysis email with an optional CSV attachment.

    Returns True on success, False if not configured or on error.
    """
    if not _CONFIGURED:
        print("  [email] SMTP not configured — skipping notification.")
        print("  [email] Set SMTP_USER and SMTP_PASS in your .env file.")
        return False

    subject = f"📊 Portfolio Analysis — {date_str}" if date_str else "📊 Portfolio Analysis"

    msg = MIMEMultipart("mixed")
    msg["From"]    = SMTP_USER
    msg["To"]      = NOTIFY_TO
    msg["Subject"] = subject

    # HTML body
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    # CSV attachment
    if csv_path:
        csv_path = Path(csv_path)
        if csv_path.exists():
            with csv_path.open("rb") as f:
                part = MIMEBase("application", "octet-stream")
                part.set_payload(f.read())
            encoders.encode_base64(part)
            part.add_header(
                "Content-Disposition",
                f"attachment; filename={csv_path.name}",
            )
            msg.attach(part)

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30) as server:
            server.ehlo()
            server.starttls()
            server.login(SMTP_USER, SMTP_PASS)
            server.sendmail(SMTP_USER, NOTIFY_TO, msg.as_string())
        print(f"  [email] ✓ Sent to {NOTIFY_TO}")
        return True
    except Exception as exc:
        print(f"  [email] ✗ Failed: {exc}")
        return False
