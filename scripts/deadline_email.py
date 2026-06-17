#!/usr/bin/env python3
"""
Daily cron script — checks for upcoming contract deadlines and sends a Gmail alert.

Cron example (runs at 8am daily):
  0 8 * * * cd /path/to/reagent && .venv/bin/python scripts/deadline_email.py
"""
import smtplib
import sys
from datetime import date
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from reagent.db.schema import init_db
from reagent.db.models import get_upcoming_deadlines
from reagent.config import SMTP_USER, SMTP_APP_PASSWORD, ALERT_EMAIL, DEADLINE_ALERT_DAYS


def build_email(deadlines: list[dict]) -> tuple[str, str]:
    today = date.today().isoformat()
    subject = f"reagent: {len(deadlines)} deadline(s) due within {DEADLINE_ALERT_DAYS} days"

    lines = [f"# Upcoming Contract Deadlines — {today}", ""]
    for d in deadlines:
        lines.append(f"- **{d['deadline_type']}** — {d['property_address']} — due {d['due_date']}")
        if d.get("notes"):
            lines.append(f"  _{d['notes']}_")
    lines += ["", "---", "reagent deadline tracker"]
    body_text = "\n".join(lines)

    html_rows = ""
    for d in deadlines:
        notes = d.get("notes", "")
        html_rows += f"<tr><td>{d['property_address']}</td><td>{d['deadline_type']}</td><td><strong>{d['due_date']}</strong></td><td>{notes}</td></tr>"

    body_html = f"""
<html><body>
<h2>Upcoming Contract Deadlines — {today}</h2>
<table border="1" cellpadding="6" cellspacing="0" style="border-collapse:collapse">
  <tr><th>Property</th><th>Type</th><th>Due Date</th><th>Notes</th></tr>
  {html_rows}
</table>
<p style="color:#888;font-size:0.9em">reagent deadline tracker</p>
</body></html>
"""
    return subject, body_text, body_html


def send_email(subject: str, body_text: str, body_html: str) -> None:
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = SMTP_USER
    msg["To"] = ALERT_EMAIL
    msg.attach(MIMEText(body_text, "plain"))
    msg.attach(MIMEText(body_html, "html"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(SMTP_USER, SMTP_APP_PASSWORD)
        server.sendmail(SMTP_USER, ALERT_EMAIL, msg.as_string())


def main() -> None:
    init_db()
    deadlines = get_upcoming_deadlines(days_ahead=DEADLINE_ALERT_DAYS)
    if not deadlines:
        print(f"No deadlines due within {DEADLINE_ALERT_DAYS} days. No email sent.")
        return

    if not SMTP_USER or not SMTP_APP_PASSWORD:
        print("SMTP not configured — printing deadlines instead:")
        for d in deadlines:
            print(f"  {d['deadline_type']} — {d['property_address']} — {d['due_date']}")
        return

    subject, body_text, body_html = build_email(deadlines)
    send_email(subject, body_text, body_html)
    print(f"Sent deadline alert: {subject}")


if __name__ == "__main__":
    main()
