"""Disposable loopback-only account lab. Run as a separate process, never on the regular server."""
import json
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import uvicorn
from fastapi.responses import HTMLResponse, JSONResponse, Response
from news_api.main import (ReaderAccount, User, create_app, email_codes, google_signin,
                           password_hash, sync_names)

HOST = "127.0.0.1:8035"
WEB = Path(__file__).resolve().parents[1] / "web" / "dist"
ROLES = {"testreader": "reader", "testeditor": "editor", "testadmin": "super_admin"}


def serve(folder):
    passwords = {name: secrets.token_urlsafe(14) for name in ROLES}
    app = create_app("sqlite:///" + (folder / "lab.db").as_posix(), folder / "media")
    with app.state.sessions() as db:
        for name, role in ROLES.items():
            fields = dict(email=name+"@example.test", password=password_hash(passwords[name]))
            db.add(ReaderAccount(**fields) if role == "reader" else
                   User(**fields, role=role, active=True, verified=True))
        db.flush()
        sync_names(db)
        db.commit()

    inbox = {}
    def deliver(email, purpose, code):
        inbox[(email, purpose)] = code

    @app.middleware("http")
    async def lab(request, call_next):
        if (not request.client or request.client.host != "127.0.0.1" or
                request.headers.get("host") != HOST or
                request.headers.get("origin", "http://"+HOST) != "http://"+HOST):
            return Response(status_code=403)
        path = request.url.path
        if path in ("/", "/index.html"):
            html = (WEB / "index.html").read_text("utf8")
            html = html.replace("<body>", '<body><div style="background:#fde9b7;color:#492510;text-align:center;padding:6px">Local test only · No real passwords or documents · Resets on restart</div>')
            js = (Path(__file__).with_name("test_portal.js")).read_text("utf8")
            response = HTMLResponse(html.replace("</body>", "<script>"+js.replace("LAB_LOGINS", json.dumps(passwords))+"</script></body>"))
        elif path == "/verification.js":
            script = (WEB / "verification.js").read_text("utf8")
            script = script.replace("verifiedStep=true;", """
            const lab=await response.json();
            form.querySelector('.verifyFields small').textContent=lab.labCode?
                'Test inbox · '+lab.labCode+' · Enter this code below within 10 minutes. No email sent.':
                'No matching test account. Use an email from the test sign-in form.';
            verifiedStep=true;""")
            response = Response(script, media_type="text/javascript")
        elif path == "/reader-auth/otp" and request.method == "POST":
            body = await request.body()
            response = await call_next(request)
            if response.status_code == 200:
                payload = json.loads(body)
                key = (payload["email"].strip().lower(), payload["purpose"])
                response = JSONResponse({"status":"requested", "resend_after":60, "labCode":inbox.pop(key,None)})
        elif path.startswith("/reader-auth/google"):
            return Response(status_code=403)
        else:
            response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    # Only this dedicated process uses a mock sender, even if Gmail is configured.
    with patch.object(email_codes, "settings", return_value=True), \
         patch.object(email_codes, "send", new=deliver), \
         patch.object(google_signin, "client_id", return_value=None):
        uvicorn.run(app, host="127.0.0.1", port=8035, proxy_headers=False, access_log=False)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="arko-lab-", ignore_cleanup_errors=True) as temp:
        serve(Path(temp))

