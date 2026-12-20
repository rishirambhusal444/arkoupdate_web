"""Email delivery and a local, interactive Gmail sender setup. Never log codes."""
from email.message import EmailMessage
from getpass import getpass
from pathlib import Path
import json
import os
import re
import smtplib
import ssl
import sys

SETTINGS = Path(__file__).resolve().parents[1] / ".data" / "sender.dpapi"


def settings():
    user = os.getenv("ARKO_SMTP_USER")
    secret = os.getenv("ARKO_SMTP_PASSWORD")
    if user and secret:
        return user, secret
    if sys.platform == "win32" and SETTINGS.exists():
        import win32crypt
        try:
            raw = win32crypt.CryptUnprotectData(SETTINGS.read_bytes(), None, None, None, 1)[1]
            return tuple(json.loads(raw))
        except Exception:
            return None
    return None


def connect():
    return smtplib.SMTP_SSL(os.getenv("ARKO_SMTP_HOST", "smtp.gmail.com"),
                            int(os.getenv("ARKO_SMTP_PORT", "465")),
                            context=ssl.create_default_context(), timeout=12)


def send(email, purpose, code):
    user, secret = settings()
    action = "create your account" if purpose == "register" else "set a new password"
    message = EmailMessage()
    message["Subject"] = "Arko Update verification code"
    message["From"] = os.getenv("ARKO_SMTP_FROM", user)
    message["To"] = email
    message.set_content(f"Your Arko Update code to {action} is {code}.\n\n"
                        "It expires in 10 minutes. Enter it only in Arko Update. "
                        "Never share it, even with staff. If you did not request it, ignore this email.")
    with connect() as smtp:
        smtp.login(user, secret)
        smtp.send_message(message)


def setup():
    import win32crypt
    print("Arko Update email setup for this Windows user")
    print("Use a dedicated Gmail sender. Only the sender needs an app password.")
    user = input("Sender Gmail address > ").strip().lower()
    if not re.fullmatch(r"[a-z0-9.]+@gmail\.com", user):
        raise SystemExit("Enter a valid sender Gmail address.")
    secret = getpass("Gmail app password (hidden, not your normal Gmail password) > ").replace(" ", "")
    if len(secret) != 16:
        raise SystemExit("Expected a 16-character Gmail app password.")
    try:
        with connect() as smtp:
            smtp.login(user, secret)
    except (OSError, smtplib.SMTPException):
        raise SystemExit("Could not authenticate the sender. Check the connection and app password.")
    data = win32crypt.CryptProtectData(json.dumps([user, secret]).encode(), "Arko sender", None, None, None, 1)
    SETTINGS.parent.mkdir(exist_ok=True, parents=True)
    tmp = SETTINGS.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(SETTINGS)
    print("Sender authenticated and saved for this Windows account. No test email was sent.")


if __name__ == "__main__":
    setup()

