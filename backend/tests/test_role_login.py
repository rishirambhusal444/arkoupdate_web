from fastapi.testclient import TestClient
from news_api.main import create_app, User, password_hash


def test_single_login_and_permissions(tmp_path,reg_code,role_form):
    app = create_app(f"sqlite:///{tmp_path / 'roles.db'}", tmp_path / "media")
    pw = "example-for-tests"
    with app.state.sessions() as s:
        for name, role in [("owner", "super_admin"), ("helper", "admin")]:
            s.add(User(email=name+"@test.local", password=password_hash(pw),
                       verified=True, active=True, role=role))
        s.commit()
    with TestClient(app, headers={"X-Arko-Reader":"1"}) as c:
        def login(name):
            response = c.post("/reader-auth/login",json={"email":name,"password":pw})
            assert response.json()=={"control":True}
            code=c.cookies["arko_transfer"]
            claim=c.post("/auth/claim")
            assert claim.status_code==200
            assert c.post("/auth/claim",headers={"cookie":"arko_transfer="+code}).status_code==401
            return {"Authorization":"Bearer "+claim.json()["token"]}
        owner=login("owner")
        assert c.get("/reader-auth/me").json()["role"]=="super_admin"
        assert c.post("/reader-auth/control").json()["role"]=="super_admin"
        admin=login("helper@test.local")
        assert c.get("/admin/users",headers=admin).status_code==200
        for path in ("/admin/settings","/admin/applications","/editorial/queue"):
            assert c.get(path,headers=admin).status_code==403
        flags=dict(readers=False,applications=False)
        assert c.put("/admin/settings",headers=admin,json=flags).status_code==403
        assert c.put("/admin/settings",headers=owner,json=flags).json()==flags
        r=dict(username="writer",email="guestdemo@gmail.com",password=pw)
        assert c.post("/reader-auth/register",json={**r,"code":"123456"}).status_code==403
        c.put("/admin/settings",headers=owner,json=dict(readers=True,applications=True))
        assert c.post("/admin/users",headers=admin,json={**r,"code":"123456"}).status_code==403
        assert c.post("/admin/users",headers=owner,json={**r,"role":"admin"}).status_code==422
        r["code"]=reg_code(c,r["email"],r["username"],pw)
        assert c.post("/reader-auth/register",json=r).status_code==201
        assert c.post("/reader-auth/login",json=dict(email="guestdemo",password=pw)).status_code==401
        assert c.post("/reader-auth/login",json=dict(email="WRITER",password=pw)).json()["username"]=="writer"
        users=c.get("/admin/users",headers=owner).json()
        path="/admin/users/"+next(x["id"] for x in users if x["role"]=="reader")
        edit=dict(role="reader",active=False,verified=False)
        assert c.patch(path,headers=admin,json=edit).status_code==403
        assert c.patch(path,headers=owner,json=edit).status_code==200
        assert c.get("/reader-auth/me").json()["email"] is None
        assert c.post("/reader-auth/login",json=dict(email="writer",password=pw)).status_code==401
        assert c.patch(path,headers=owner,json={**edit,"active":True}).status_code==200
        assert c.post("/reader-auth/login",json=dict(email="writer",password=pw)).status_code==200
        details=dict(role="editor",display_name="Test Writer",district="Kaski",organization="Independent",experience="Reporting for 4 years")
        assert c.patch(path,headers=owner,json={**details,"verified":True,"active":True}).status_code==409
        apply="/reader-auth/apply"
        assert c.post(apply,json=details).status_code==422
        details["role"]="reporter"
        assert c.post(apply,json={"role":"editor"}).status_code==422
        assert c.post(apply,json={**details,"role":"super_admin"}).status_code==422
        assert c.post("/reader-auth/control").status_code==401
        for role in ("contributor","reporter","editor","senior_editor"):
            form=role_form(role)
            del form["files"]["photo"]
            assert c.post(apply,**form).status_code==422
        for role in ("admin","super_admin"):
            for endpoint in (apply,"/reader-auth/editor-application"):
                assert c.post(endpoint,**role_form(role)).status_code==422
            for endpoint in ("/auth/application","/auth/editor-application"):
                assert c.post(endpoint,headers=admin,**role_form(role)).status_code==422
        assert c.post(apply,**role_form("reporter")).status_code==201
        assert c.post(apply,**role_form("reporter")).status_code==409
        assert c.post("/auth/login",json=dict(email="writer",password=pw)).status_code==401
        path="/admin/applications/"+c.get("/admin/applications",headers=owner).json()[0]["id"]
        ok=dict(decision="approved",checked=True)
        assert c.post(path,headers=admin,json=ok).status_code==403
        assert c.post(path,headers=owner,json={"decision":"approved"}).status_code==422
        assert c.post(path,headers=owner,json={"decision":"rejected","note":"Need experience"}).status_code==200
        assert c.get("/reader-auth/me").json()["application"]["status"]=="rejected"
        assert c.post(path,headers=owner,json=ok).status_code==409
        result=c.post(apply,**role_form("reporter"))
        path="/admin/applications/"+result.json()["id"]
        assert c.post(path,headers=owner,json=ok).status_code==200
        assert c.get("/reader-auth/me").json()["email"] is None
        editor=login("writer")
        assert c.get("/contributions",headers=editor).status_code==200
        assert c.get("/admin/users",headers=editor).status_code==403
        assert c.post("/reader-auth/register",json=r).status_code==409
        assert c.post("/reader-auth/control").json()["role"]=="reporter"
        assert c.post("/reader-auth/logout").status_code==200
        assert c.post("/reader-auth/control").status_code==401
        assert c.get("/contributions",headers=editor).status_code==401
