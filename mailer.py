"""Sends verification / reset emails through any SMTP server (free with Gmail).

Set these in Streamlit Cloud → App settings → Secrets (never put them in GitHub):

    [smtp]
    host = "smtp.gmail.com"
    port = 465
    user = "yourname@gmail.com"
    password = "your 16-letter app password"
    sender = "FavorLink <yourname@gmail.com>"

If no SMTP settings exist, the app runs in DEMO MODE and shows the code on screen.
"""
import smtplib
import ssl
from email.message import EmailMessage

import streamlit as st


def smtp_settings():
    try:
        cfg = st.secrets.get("smtp")
    except Exception:  # no secrets file at all
        return None
    if cfg and cfg.get("host") and cfg.get("user") and cfg.get("password"):
        return cfg
    return None


def email_enabled():
    return smtp_settings() is not None


SUBJECTS = {"verify": "Your FavorLink verification code", "reset": "Your FavorLink password reset code"}
INTRO = {"verify": "Welcome to FavorLink! Use this code to verify your email address:",
         "reset": "We received a request to reset your FavorLink password. Use this code:"}


def send_code(to_email, code, purpose):
    """Returns True if the email was sent, False if it failed or email is not set up."""
    cfg = smtp_settings()
    if not cfg:
        return False
    msg = EmailMessage()
    msg["Subject"] = SUBJECTS[purpose]
    msg["From"] = cfg.get("sender", cfg["user"])
    msg["To"] = to_email
    text = (f"{INTRO[purpose]}\n\n    {code}\n\nThis code expires in 10 minutes. "
            "If you didn't ask for it, you can ignore this email.\n\n— FavorLink")
    msg.set_content(text)
    msg.add_alternative(f"""
    <div style="font-family:Arial,sans-serif;max-width:480px;margin:auto;padding:24px;
                border-radius:16px;background:#F3F7F5">
      <h2 style="color:#0F8A5F;margin:0 0 8px">🔗 FavorLink</h2>
      <p style="color:#1B2A24">{INTRO[purpose]}</p>
      <div style="font-size:34px;letter-spacing:10px;font-weight:bold;color:#1B2A24;
                  background:#fff;border-radius:12px;padding:16px;text-align:center">{code}</div>
      <p style="color:#64748B;font-size:13px">This code expires in 10 minutes.
         If you didn't ask for it, you can safely ignore this email.</p>
    </div>""", subtype="html")
    try:
        port = int(cfg.get("port", 465))
        if port == 465:
            with smtplib.SMTP_SSL(cfg["host"], port, context=ssl.create_default_context(), timeout=15) as s:
                s.login(cfg["user"], cfg["password"])
                s.send_message(msg)
        else:
            with smtplib.SMTP(cfg["host"], port, timeout=15) as s:
                s.starttls(context=ssl.create_default_context())
                s.login(cfg["user"], cfg["password"])
                s.send_message(msg)
        return True
    except Exception:
        return False


def send_alert(to_email, subject, text):
    """Security alert email. Silently skipped when email isn't set up or the address is a demo one."""
    cfg = smtp_settings()
    if not cfg or to_email.endswith("@demo.com"):
        return False
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = cfg.get("sender", cfg["user"])
    msg["To"] = to_email
    msg.set_content(f"{text}\n\nIf this wasn't you, reset your password right away from the log-in page.\n\n— FavorLink")
    try:
        port = int(cfg.get("port", 465))
        if port == 465:
            with smtplib.SMTP_SSL(cfg["host"], port, context=ssl.create_default_context(), timeout=15) as s:
                s.login(cfg["user"], cfg["password"])
                s.send_message(msg)
        else:
            with smtplib.SMTP(cfg["host"], port, timeout=15) as s:
                s.starttls(context=ssl.create_default_context())
                s.login(cfg["user"], cfg["password"])
                s.send_message(msg)
        return True
    except Exception:
        return False
