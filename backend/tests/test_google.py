from fastapi.testclient import TestClient
import pytest
from news_api import google_signin
from news_api.main import create_app, GoogleLink, User, ReaderAccount, SignupOptions, password_hash

path="/reader-auth/google/"
email="sample@gmail.com"


@pytest.fixture
def flow(tmp_path,monkeypatch):
    monkeypatch.setattr(google_signin,"client_id",lambda:"123-test.apps.googleusercontent.com")
    app=create_app(f"sqlite:///{tmp_path / 'test.db'}", tmp_path/"media")
    claims=dict(email=email,email_verified=True,sub="test-subject")
    def verify(token,transport,audience):
        assert audience=="123-test.apps.googleusercontent.com"
        if token!="sample-token":
            raise ValueError()
        return claims
    monkeypatch.setattr(google_signin.id_token,"verify_oauth2_token",verify)
    with TestClient(app,headers={"X-Arko-Reader":"1"}) as client:
        def start(**override):
            claims.update(nonce=client.post(path+"start").json()["nonce"])
            claims.update(override)
            return client.post(path+"verify",json={"credential":"sample-token"})
        yield client,start


def test_reader(flow):
    c,start=flow
    assert start().json()["next"]=="username"
    assert c.post(path+"finish",json={"username":"tester","role":"admin"}).status_code==422
    assert c.post(path+"finish",json={"username":"tester"}).json()["username"]=="tester"
    assert c.post(path+"finish",json={"username":"another"}).status_code==401
    assert c.get("/admin/users").status_code==401
    assert c.post("/reader-auth/logout").status_code==200
    assert start().json()["username"]=="tester"
    with c.app.state.sessions() as db:
        assert db.query(ReaderAccount).count()==1
        assert db.query(GoogleLink).count()==1
        assert db.query(User).count()==0
    assert start(sub="unrelated-subject").status_code==409


def test_admin_link(flow):
    c,start=flow
    with c.app.state.sessions() as db:
        db.add(User(email=email,role="super_admin",active=True,verified=True,password=password_hash("test-password")))
        db.commit()
    assert start().json()["next"]=="link"
    assert c.post(path+"finish",json={"password":"wrong"}).status_code==401
    assert c.post("/auth/claim").status_code==401
    assert start().json()["next"]=="link"
    assert c.post(path+"finish",json={"password":"test-password"}).json()=={"control":True}
    assert c.post("/auth/claim").json()["role"]=="super_admin"
    assert start().json()=={"control":True}
    assert c.post("/auth/claim").json()["role"]=="super_admin"
    with c.app.state.sessions() as db:
        db.query(User).one().active=False
        db.commit()
    assert start().status_code==403
    assert c.post("/auth/claim").status_code==401


def test_guards(flow,monkeypatch):
    c,start=flow
    assert c.post(path+"verify",json={"credential":"sample-token"}).status_code==401
    assert start(nonce="wrong").status_code==401
    assert start(email_verified=False).status_code==401
    assert start(email_verified=True,email="test@example.test").status_code==401
    assert c.post(path+"verify",json={"credential":"bad"}).status_code==401
    assert start(email=email).status_code==200
    with c.app.state.sessions() as db:
        db.add(SignupOptions(id=1,readers=False,applications=True))
        db.commit()
    assert c.post(path+"finish",json={"username":"tester"}).status_code==403
    assert start().status_code==403
    monkeypatch.setattr(google_signin,"client_id",lambda:"")
    assert not c.get("/reader-config.json").json()["google"]
    assert c.post(path+"start").status_code==503

