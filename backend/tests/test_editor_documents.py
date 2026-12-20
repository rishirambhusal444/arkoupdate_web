from io import BytesIO
from PIL import Image
from fastapi.testclient import TestClient
from news_api.main import create_app, User, password_hash, EditorEvidence, AgreementAcceptance


def sample(fmt="PNG"):
    stream=BytesIO()
    Image.new("RGB",(20,20),"white").save(stream,fmt)
    return stream.getvalue()


def test_editor_documents(tmp_path,reg_code):
    app=create_app(f"sqlite:///{tmp_path / 'db.sqlite'}",tmp_path/"media")
    pw="example-for-test"
    with app.state.sessions() as session:
        for role in ("super_admin","admin","reporter"):
            session.add(User(email=role+"@example.test",role=role,active=True,verified=True,password=password_hash(pw)))
        session.commit()
    with TestClient(app,headers={"X-Arko-Reader":"1"}) as client:
        def auth(name):
            res=client.post("/auth/login",json={"email":name,"password":pw})
            return {"Authorization":"Bearer "+res.json()["token"]}
        su,admin=auth("super_admin"),auth("admin")
        assert client.post("/reader-auth/register",json=dict(email="exampleid@gmail.com",username="testauthor",password=pw,code=reg_code(client,"exampleid@gmail.com","testauthor",pw))).status_code==201
        path="/reader-auth/editor-application"
        fields=dict(role="editor",address="Sample street",purpose="Community news",method="details",citizenship="Example ID only")
        files={"photo":("document.pdf",sample("PDF"))}
        assert client.post(path,data=fields,files=files).status_code==422
        fields.update(accepted="yes",terms_language="en",terms_version="editor-1")
        api="/admin/role-agreements"
        assert client.get(api).status_code==401
        assert len(client.get(api,headers=su).json())==4
        change=dict(version="editor-1",en="Only report verified information.",ne="प्रमाणित विवरण मात्र दिनुहोस्।")
        assert client.put(api+"/admin",headers=admin,json=change).status_code==422
        assert client.put(api+"/editor",headers=admin,json=change).status_code==200
        assert client.put(api+"/editor",headers=su,json=change).status_code==409
        assert client.get("/agreements/role/ne?role=editor").json()["text"][1]==change["ne"]
        assert client.get("/agreements/role/en?role=reporter").json()["version"]=="reporter-1"
        assert client.post(path,data=fields,files=files).status_code==412
        fields["terms_version"]="editor-2"
        assert client.post(path,data={**fields,"accepted":"no"},files=files).status_code==422
        assert client.post(path,data=fields).status_code==422
        assert client.post(path,data=fields,files={"photo":("bad.png",b"invalid")}).status_code==422
        assert client.post(path,data=fields,files={"photo":("large.jpg",b"x"*(5*1024*1024+1))}).status_code==413
        response=client.post(path,data=fields,files=files)
        assert response.status_code==201,response.text
        assert "Example ID" not in response.text
        rid=response.json()["id"]
        with app.state.sessions() as session:
            record=session.get(EditorEvidence,rid)
            assert b"Sample street" not in record.details and not record.agreement.startswith(b"%PDF")
        review="/admin/applications/"+rid
        evidence=review+"/evidence/"
        for part in ("details","photo","agreement"):
            assert client.get(evidence+part).status_code==401
            assert client.get(evidence+part,headers=admin).status_code==403
        receipt=client.get(evidence+"agreement",headers=su).json()
        assert receipt["text"][1]==change["en"] and receipt["version"]=="editor-2"
        assert client.put(api+"/editor",headers=su,json={**change,"version":"editor-2","en":"New role agreement text."}).status_code==200
        assert client.get(evidence+"agreement",headers=su).json()==receipt
        assert client.get(evidence+"details",headers=su).json()["address"]=="Sample street"
        with app.state.sessions() as session:
            session.get(EditorEvidence,rid).photo=None
            session.commit()
        assert client.get("/admin/applications",headers=su).json()[0]["documents"] is False
        assert client.post(review,headers=su,json=dict(decision="approved",checked=True)).status_code==409
        assert client.post(review,headers=su,json=dict(decision="rejected",note="Resubmit")).status_code==200
        assert client.get(evidence+"details",headers=su).status_code==404
        assert client.get(evidence+"photo",headers=su).status_code==404
        with app.state.sessions() as session:
            assert session.get(AgreementAcceptance,rid).receipt==receipt
        fields["terms_version"]="editor-3"
        png=sample()
        response=client.post(path,data=fields,files={**files,"photo":("c.png",png)})
        assert response.status_code==201
        rid=response.json()["id"]
        review="/admin/applications/"+rid
        assert client.get(review+"/evidence/photo",headers=su).content==png
        assert client.post(review,headers=su,json=dict(decision="approved",checked=True)).status_code==200
        with app.state.sessions() as session:
            assert session.get(EditorEvidence,rid) is None
        editor=auth("testauthor")
        assert client.get("/editorial/queue",headers=editor).status_code==200
        assert client.put(api+"/editor",headers=editor,json=change).status_code==403
        fields["role"]="senior_editor"
        fields["terms_version"]="senior_editor-1"
        assert client.post("/auth/editor-application",headers=editor,data=fields,files={**files,"photo":("c.png",png)}).status_code==201

