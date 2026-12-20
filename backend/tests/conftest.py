import pytest
from news_api import email_codes


@pytest.fixture(autouse=True)
def outbox(monkeypatch):
    sent = []
    monkeypatch.setattr(email_codes, "settings", lambda: ("test", "test"))
    monkeypatch.setattr(email_codes, "send", lambda *args: sent.append(args))
    return sent


@pytest.fixture
def reg_code(outbox):
    def request(client, email, username, password):
        response = client.post("/reader-auth/otp", headers={"X-Arko-Reader":"1"},
                               json={"purpose":"register","email":email,"username":username,"password":password})
        assert response.status_code == 200
        assert outbox[-1][:2] == (email.lower(), "register")
        return outbox[-1][2]
    return request



@pytest.fixture
def role_form():
    from io import BytesIO
    from PIL import Image
    src = BytesIO()
    Image.new("RGB", (20,20), "white").save(src, "PNG")
    def form(role):
        return dict(data=dict(role=role, address="Sample street", purpose="Local coverage", accepted="yes", terms_version=role+"-1", terms_language="en"),
                    files={k:("test.png", src.getvalue()) for k in ("photo",)})
    return form
