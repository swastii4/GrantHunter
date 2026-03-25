"""
notifier/email_alert.py — Send real email alerts via Gmail SMTP.

Setup:
  1. Enable 2FA on your Gmail account
  2. Go to: Google Account → Security → App Passwords
  3. Generate a 16-character app password
  4. Add to .env: GMAIL_SENDER, GMAIL_APP_PASSWORD, GMAIL_RECIPIENT
"""

import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text      import MIMEText
from datetime             import datetime
from dotenv               import load_dotenv

load_dotenv()

SENDER    = os.getenv("GMAIL_SENDER", "")
PASSWORD  = os.getenv("GMAIL_APP_PASSWORD", "")
RECIPIENT = os.getenv("GMAIL_RECIPIENT", "")


def _build_html(new_matches: list, student_name: str) -> str:
    cards = ""
    for m in new_matches:
        strength_color = {
            "Strong":   "#276749",
            "Moderate": "#2c5282",
            "Partial":  "#744210",
        }.get(m.get("match_strength", "Moderate"), "#2c5282")

        cards += f"""
        <div style="border:1px solid #e2e8f0;border-radius:10px;padding:18px;
                    margin-bottom:16px;background:#f7fafc;">
          <h3 style="color:#1a365d;margin:0 0 8px 0;font-size:1rem">
            {m.get('title', 'Scholarship')}
          </h3>
          <span style="background:{strength_color};color:white;padding:3px 10px;
                       border-radius:20px;font-size:0.75rem;font-weight:700;">
            {m.get('match_strength','Moderate')} Match
          </span>
          <p style="margin:10px 0 4px 0;color:#4a5568;font-size:0.88rem">
            💡 {m.get('reason', '')}
          </p>
          <p style="margin:4px 0;color:#718096;font-size:0.83rem">
            💰 {m.get('amount','N/A')} &nbsp;|&nbsp; 📅 Deadline: {m.get('deadline','N/A')}
          </p>
          <a href="{m.get('url','#')}"
             style="display:inline-block;margin-top:12px;padding:8px 18px;
                    background:#2b6cb0;color:white;border-radius:6px;
                    text-decoration:none;font-size:0.85rem;font-weight:600;">
            Apply Now →
          </a>
        </div>"""

    return f"""
    <html><body style="font-family:'Segoe UI',sans-serif;max-width:600px;
                       margin:0 auto;padding:24px;color:#1a202c;">
      <div style="background:#1a365d;padding:20px 24px;border-radius:10px;
                  margin-bottom:24px;">
        <h1 style="color:white;margin:0;font-size:1.3rem">🎓 GrantHunter</h1>
        <p style="color:#90cdf4;margin:4px 0 0 0;font-size:0.85rem">
          New scholarships matched for you
        </p>
      </div>

      <p style="font-size:0.95rem;margin-bottom:20px;">
        Hi <strong>{student_name}</strong>, we found
        <strong>{len(new_matches)} new scholarship(s)</strong>
        matching your profile:
      </p>

      {cards}

      <p style="font-size:0.8rem;color:#a0aec0;margin-top:24px;
                border-top:1px solid #e2e8f0;padding-top:16px;">
        Sent by GrantHunter on {datetime.now().strftime('%d %b %Y at %I:%M %p')}.
        Open <a href="http://localhost:8000/matches">your dashboard</a> to see all matches.
      </p>
    </body></html>"""


def send_email_alert(new_matches: list, student_name: str = "Student") -> bool:
    """
    Send an email alert for newly matched scholarships.
    Returns True if sent successfully, False otherwise.
    """
    if not new_matches:
        return False

    if not SENDER or not PASSWORD or not RECIPIENT:
        print("⚠  Email not configured. Add GMAIL_SENDER, GMAIL_APP_PASSWORD, "
              "GMAIL_RECIPIENT to .env")
        return False

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"🎓 {len(new_matches)} New Scholarship Match(es) — GrantHunter"
        msg["From"]    = SENDER
        msg["To"]      = RECIPIENT

        # Plain text fallback
        plain = f"Hi {student_name},\n\nGrantHunter found {len(new_matches)} new scholarship(s):\n\n"
        for m in new_matches:
            plain += f"• {m.get('title','')}\n  Amount: {m.get('amount','')}\n  Deadline: {m.get('deadline','')}\n  Apply: {m.get('url','')}\n\n"

        msg.attach(MIMEText(plain, "plain"))
        msg.attach(MIMEText(_build_html(new_matches, student_name), "html"))

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
            smtp.login(SENDER, PASSWORD)
            smtp.sendmail(SENDER, RECIPIENT, msg.as_string())

        print(f"✉️  Email alert sent to {RECIPIENT} ({len(new_matches)} matches)")
        return True

    except smtplib.SMTPAuthenticationError:
        print("❌ Gmail authentication failed. Check your App Password in .env")
        return False
    except Exception as e:
        print(f"❌ Email send failed: {e}")
        return False
