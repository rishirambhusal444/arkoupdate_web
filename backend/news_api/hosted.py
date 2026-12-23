"""Render testing deployment. All credentials come from the private service environment."""
import base64
import hashlib
import os
import secrets
from sqlalchemy import delete, select, text
from . import google_signin
from sqlalchemy.engine import make_url
from .main import (create_app, User, ReaderAccount, ReaderSession, ReaderBlock,
                   GoogleLink, SignupOptions, password_hash, sync_names)

def provision(s, credentials):
    if s.scalar(select(User.id).limit(1)):
        return
    for name, role, secret in credentials:
        if len(secret)<32:
            raise RuntimeError("Missing initial newsroom password")
        s.add(User(email=name+"@newsroom.invalid", role=role, verified=True,
                   active=True, password=password_hash(secret)))
    s.flush()
    sync_names(s)
    if not s.get(SignupOptions,1):
        s.add(SignupOptions(id=1,readers=False,applications=False))
    s.commit()

def enable_google_readers_once(s):
    # Preserve future changes to the administrator's registration switch.
    if not google_signin.client_id():
        return
    s.execute(text("CREATE TABLE IF NOT EXISTS hosted_migrations (name VARCHAR(80) PRIMARY KEY)"))
    applied = s.execute(text(
        "INSERT INTO hosted_migrations (name) VALUES ('google_readers_v1') "
        "ON CONFLICT (name) DO NOTHING RETURNING name"
    )).scalar()
    if applied:
        s.get(SignupOptions, 1).readers = True
    s.commit()


def enable_role_applications_once(s):
    """Open the reader-to-newsroom application path once; admins retain the switch."""
    s.execute(text("CREATE TABLE IF NOT EXISTS hosted_migrations (name VARCHAR(80) PRIMARY KEY)"))
    applied = s.execute(text(
        "INSERT INTO hosted_migrations (name) VALUES ('role_applications_v1') "
        "ON CONFLICT (name) DO NOTHING RETURNING name"
    )).scalar()
    if applied:
        s.get(SignupOptions, 1).applications = True
    s.commit()


def promote_verified_google_owner_once(s):
    """Move one explicitly configured, Google-linked reader to the staff directory."""
    email = os.environ.get("ARKO_OWNER_GOOGLE_EMAIL", "").strip().lower()
    if not email:
        return
    s.execute(text("CREATE TABLE IF NOT EXISTS hosted_migrations (name VARCHAR(80) PRIMARY KEY)"))
    if s.execute(text("SELECT name FROM hosted_migrations WHERE name='google_owner_v1'")).scalar():
        return
    reader = s.scalar(select(ReaderAccount).where(ReaderAccount.email == email))
    if (not reader or s.scalar(select(User.id).where(User.email == email))
            or not s.scalar(select(GoogleLink.subject).where(GoogleLink.account_id == reader.id))
            or s.get(ReaderBlock, reader.id)):
        raise RuntimeError("Configured owner must be an active Google-linked reader")
    s.execute(delete(ReaderSession).where(ReaderSession.reader_id == reader.id))
    s.add(User(id=reader.id, email=email, password=password_hash(secrets.token_urlsafe(48)),
               role="super_admin", verified=True, active=True))
    s.delete(reader)
    s.flush()
    s.execute(text("INSERT INTO hosted_migrations (name) VALUES ('google_owner_v1')"))
    s.commit()


def create_hosted():
    url=make_url(os.environ["NEWS_DATABASE_URL"])
    if url.drivername not in ("postgres","postgresql","postgresql+psycopg"):
        raise RuntimeError("A PostgreSQL database is required")
    secret=os.environ["ARKO_VAULT_SECRET"].encode()
    os.environ["ARKO_EVIDENCE_KEY"]=base64.urlsafe_b64encode(hashlib.sha256(secret).digest()).decode()
    app=create_app(url.set(drivername="postgresql+psycopg").render_as_string(hide_password=False))
    with app.state.sessions() as session:
        provision(session,[
            ("superadmin","super_admin",os.environ["ARKO_ADMIN_PASSWORD"]),
            ("publisher","editor",os.environ["ARKO_PUBLISHER_PASSWORD"]),
            ("reviewer","senior_editor",os.environ["ARKO_REVIEWER_PASSWORD"])])
        enable_google_readers_once(session)
        promote_verified_google_owner_once(session)
        enable_role_applications_once(session)
    return app
