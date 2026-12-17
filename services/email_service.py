import os
import smtplib
from email.message import EmailMessage
from pathlib import Path
from dotenv import dotenv_values
from flask import current_app


def get_smtp_credentials() -> tuple[str, int, str, str]:
    """Read SMTP settings dynamically from Flask config, environment, and .env file."""
    env_path = Path(__file__).resolve().parent.parent / ".env"
    dotenv_map = dotenv_values(env_path) if env_path.exists() else {}

    smtp_user = (
        dotenv_map.get("SMTP_USER")
        or os.environ.get("SMTP_USER")
        or current_app.config.get("SMTP_USER", "")
        or ""
    ).strip()
    smtp_password = (
        dotenv_map.get("SMTP_PASSWORD")
        or os.environ.get("SMTP_PASSWORD")
        or current_app.config.get("SMTP_PASSWORD", "")
        or ""
    ).replace(" ", "").strip()
    smtp_host = (
        dotenv_map.get("SMTP_HOST")
        or os.environ.get("SMTP_HOST")
        or current_app.config.get("SMTP_HOST", "")
        or ""
    ).strip()
    if not smtp_host and smtp_user:
        smtp_host = "smtp.gmail.com"
    port_raw = (
        dotenv_map.get("SMTP_PORT")
        or os.environ.get("SMTP_PORT")
        or current_app.config.get("SMTP_PORT", 587)
        or 587
    )
    smtp_port = int(port_raw)
    return smtp_host, smtp_port, smtp_user, smtp_password


def send_otp_email(to_email: str, full_name: str, otp_code: str) -> tuple[bool, str]:
    """
    Send a 6-digit verification OTP to the user's email address via SMTP (Gmail or custom SMTP).
    Returns (sent: bool, status_detail: str).
    """
    smtp_host, smtp_port, smtp_user, smtp_password = get_smtp_credentials()

    if not (smtp_host and smtp_user and smtp_password):
        return False, "not_configured"

    msg = EmailMessage()
    msg["Subject"] = "HomeCrew Email Verification OTP"
    msg["From"] = f"HomeCrew Verification <{smtp_user}>"
    msg["To"] = to_email

    plain_body = (
        f"Hello {full_name},\n\n"
        f"Your 6-digit HomeCrew email verification code is: {otp_code}\n"
        "This code expires in 15 minutes.\n\n"
        "If you did not create a HomeCrew account, please ignore this email."
    )
    html_body = f"""
    <div style="font-family:sans-serif;max-width:520px;margin:auto;padding:24px;border:1px solid #e2e8f0;border-radius:12px;">
      <h2 style="color:#0f766e;margin-top:0;">HomeCrew Verification</h2>
      <p>Hello <strong>{full_name}</strong>,</p>
      <p>Use the 6-digit OTP below to verify your email address:</p>
      <div style="background:#f0fdfa;border:1px solid #99f6e4;border-radius:10px;padding:16px;text-align:center;margin:16px 0;">
        <span style="font-size:28px;font-weight:800;letter-spacing:6px;color:#0f172a;">{otp_code}</span>
      </div>
      <p style="color:#64748b;font-size:13px;">This code is valid for 15 minutes.</p>
    </div>
    """
    msg.set_content(plain_body)
    msg.add_alternative(html_body, subtype="html")

    try:
        if smtp_port == 465:
            with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=15) as server:
                server.login(smtp_user, smtp_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(smtp_user, smtp_password)
                server.send_message(msg)
        return True, "sent"
    except Exception as exc:
        current_app.logger.warning("Failed to send OTP email to %s: %s", to_email, exc)
        return False, f"error: {exc}"
