"""Google Identity Services web client. A public client ID is the only OAuth setting."""
import os
import re
import hmac
from pathlib import Path

from fastapi import HTTPException
from google.auth import exceptions
from google.auth.transport.requests import Request
from google.oauth2 import id_token

CLIENT_PATH = Path(__file__).resolve().parents[1] / ".data" / "google-client-id.txt"


def client_id():
    value = os.getenv("ARKO_GOOGLE_CLIENT_ID", "").strip()
    if not value and CLIENT_PATH.is_file():
        value = CLIENT_PATH.read_text(encoding="utf8").strip()
    return value if re.fullmatch(r"\d+-[A-Za-z0-9_-]+\.apps\.googleusercontent\.com", value) else ""


def verified(credential, nonce, audience):
    try:
        claims = id_token.verify_oauth2_token(credential, Request(), audience=audience)
    except exceptions.TransportError:
        raise HTTPException(503, "Google verification unavailable") from None
    except (ValueError, exceptions.GoogleAuthError, KeyError, TypeError):
        raise HTTPException(401, "Invalid Google sign-in") from None
    subject = claims.get("sub")
    email = claims.get("email")
    received = claims.get("nonce")
    if (not isinstance(received, str) or not hmac.compare_digest(received.encode(), nonce.encode())
            or not isinstance(subject, str) or not 1 <= len(subject) <= 255
            or claims.get("email_verified") is not True or not isinstance(email, str)
            or not re.fullmatch(r"[a-z0-9]+(?:\.[a-z0-9]+)*@gmail\.com", email.lower())):
        raise HTTPException(401, "Use a verified Gmail account")
    return subject, email.lower()


if __name__ == "__main__":
    print("Arko Update - Google sign-in setup")
    print("Use a Web application client. Add both http://localhost and http://localhost:8031")
    print("under Authorized JavaScript origins. Never enter a client secret here.")
    value = input("Public Google client ID > ").strip()
    if not re.fullmatch(r"\d+-[A-Za-z0-9_-]+\.apps\.googleusercontent\.com", value):
        raise SystemExit("Invalid Google Web client ID. No changes made.")
    CLIENT_PATH.parent.mkdir(parents=True, exist_ok=True)
    CLIENT_PATH.write_text(value, encoding="utf8")
    print("Saved. Open http://localhost:8031 and choose Profile.")

