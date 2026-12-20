import pytest
from fastapi.testclient import TestClient
from news_api import email_codes
from news_api.main import create_app, EmailCode, User, password_hash


@pytest.fixture
def api(tmp_path):
    app=create_app(f"sqlite:///{tmp_path / 'test.db'}",tmp_path/'media')
    with TestClient(app,headers={'X-Arko-Reader':'1'}) as c:
        yield c


def test_register_reset_and_replay(api, outbox, reg_code):
    email="newreader@gmail.com"
    username="newreader"
    old="example-password"
    base="/reader-auth/"
    account=dict(email=email,username=username,password=old)
    assert api.post(base+'register',json=account).status_code==422
    code=reg_code(api,email,username,old)
    assert api.get(base+"me").json()=={"email":None}
    assert api.post(base+"login",json=dict(email=email,password=old)).status_code==401
    for change in [dict(password="an-unrelated-password"),dict(username="other")]:
        assert api.post(base+"register",json={**account,**change,"code":code}).status_code==400
    assert len(code)==6 and code.isdigit()
    assert api.post(base+'register',json={**account,'email':'other@gmail.com','code':code}).status_code==400
    assert api.post(base+'register',json={**account,'code':code}).status_code==201
    previous=api.cookies['arko_reader']
    data=dict(email=email,password="new-test-password",code=code)
    assert api.post(base+'password',json=data).status_code==400
    request=dict(email=email,purpose="password")
    issued=api.post(base+'otp',json=request)
    assert issued.status_code==200 and "code" not in issued.json()
    assert api.post(base+'otp',json=request).status_code==429
    data["code"]=outbox[-1][2]
    assert api.post(base+'password',json=data).status_code==200
    assert api.post(base+'password',json=data).status_code==400
    assert api.get(base+'me',headers={"cookie":"arko_reader="+previous}).json()=={"email":None}
    assert api.post(base+'login',json=dict(email=email,password=old)).status_code==401
    assert api.post(base+'login',json=dict(email=username,password=data["password"])).status_code==200


def test_attempts_expiry_and_resend(api,outbox,reg_code):
    email="expiry@gmail.com"
    username="sample"
    reg=dict(email=email,username=username,password="example-password")
    first=reg_code(api,email,username,reg["password"])
    def use(code):
        return api.post("/reader-auth/register",json={**reg,"code":code}).status_code
    wrong="000001" if first=="000000" else "000000"
    for _ in range(5):
        assert use(wrong)==400
    assert use(first)==400
    def age(seconds):
        with api.app.state.sessions() as db:
            item=db.get(EmailCode,"register:"+email)
            assert item.digest != first
            item.sent-=seconds
            db.commit()
    age(61)
    second=reg_code(api,email,username,reg["password"])
    if second!=first:
        assert use(first)==400
    age(601)
    assert use(second)==400


def test_failed_delivery_blocks_password(api,monkeypatch):
    data=dict(email="example@gmail.com",username="example",purpose="register",password="example-test-password")
    monkeypatch.setattr(email_codes,"settings",lambda:None)
    assert api.post("/reader-auth/otp",json=data).status_code==503
    monkeypatch.setattr(email_codes,"settings",lambda:True)
    def fail(*args):
        raise OSError("transport failed")
    monkeypatch.setattr(email_codes,"send",fail)
    assert api.post("/reader-auth/otp",json=data).status_code==503
    with api.app.state.sessions() as db:
        assert db.get(EmailCode,"register:example@gmail.com").digest==""


def test_admin_password_and_unknown_account(api,outbox):
    email="owner@example.test"
    with api.app.state.sessions() as db:
        db.add(User(email=email,role="super_admin",verified=True,active=True,password=password_hash("existing-test-password")))
        db.commit()
    def login(pw):
        return api.post('/auth/login',json=dict(email=email,password=pw))
    session=login("existing-test-password").json()["token"]
    headers={"Authorization":"Bearer "+session}
    assert api.get("/admin/users",headers=headers).status_code==200
    for address in ["unknown@example.test",email]:
        assert api.post("/reader-auth/otp",json=dict(email=address,purpose="password")).status_code==200
    assert len(outbox)==1
    assert api.post("/reader-auth/password",json=dict(email=email,password="new-owner-password",code=outbox[0][2])).status_code==200
    assert api.get("/admin/users",headers=headers).status_code==401
    assert login("new-owner-password").json()["role"]=="super_admin"

