"""Render testing deployment. All credentials come from the private service environment."""
import base64
import hashlib
import os
from sqlalchemy import select, text
from . import google_signin
from sqlalchemy.engine import make_url
from .main import create_app, User, SignupOptions, password_hash, sync_names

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
    return app
