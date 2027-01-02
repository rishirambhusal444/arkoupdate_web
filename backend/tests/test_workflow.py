import hashlib
import time
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from news_api.main import Article, ArticlePresentation, ReporterProfile, Session, User, create_app, password_hash


@pytest.fixture
def setup(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", tmp_path / "media")
    tokens = {}
    with app.state.sessions() as s:
        for role in ("reporter", "editor", "senior_editor", "unverified", "contributor"):
            u = User(email=role + "@test.local", password=password_hash("test-password"),
                     role=role if role != "unverified" else "reporter", verified=role != "unverified")
            s.add(u); s.flush()
            if role in ("reporter", "contributor"):
                s.add(ReporterProfile(user_id=u.id, display_name="Test Reporter", district="Kathmandu", organization="Test"))
            s.add(Session(token_hash=hashlib.sha256(role.encode()).hexdigest(), user_id=u.id, expires=int(time.time()) + 1000))
            tokens[role] = {"Authorization": "Bearer " + role}
        s.commit()
    with TestClient(app) as c:
        yield c, tokens, app


def draft(c, headers, title="DOTM transport example"):
    return c.post("/contributions", headers=headers, json={
        "title": title, "summary": "A fictional notice for transport testing.",
        "body": "A fictional DOTM transport announcement used only in an automated test.",
        "place": {"lat": 27.7, "lon": 85.32}, "category": "Transport", "source": "Test source reference",
        "event_time": "2026-09-29"})


def test_private_review_publish(setup):
    c, h, _ = setup
    assert draft(c, {}).status_code == 401
    assert draft(c, h["unverified"]).status_code == 403
    a = draft(c, h["reporter"]).json(); aid = a["id"]
    assert c.get("/articles").json() == []
    assert c.get("/reader-feed.json").json() == []
    assert c.get(f"/articles/{aid}").status_code == 404
    assert c.post("/assistant/search", json={"query": "DOTM"}).json()["articles"] == []
    assert c.get("/editorial/queue", headers=h["reporter"]).status_code == 403
    assert c.post(f"/contributions/{aid}/submit", headers=h["editor"]).status_code == 404
    assert c.post(f"/contributions/{aid}/submit", headers=h["reporter"]).status_code == 200
    decision = {"action": "publish", "reason": "Evidence checked", "importance": 5, "scope": "national"}
    assert c.post(f"/editorial/{aid}/decision", headers=h["editor"], json=decision).status_code == 403
    result = c.post(f"/editorial/{aid}/decision", headers=h["senior_editor"], json=decision)
    assert result.status_code == 200 and result.json()["id"] == aid
    assert [row["id"] for row in c.get("/reader-feed.json").json()] == [aid]
    assert c.post(f"/contributions/{aid}/submit", headers=h["reporter"]).status_code == 409
    assert c.post("/assistant/search", json={"query": "license"}).json()["articles"][0]["id"] == aid
    assert c.post("/assistant/search", json={"query": "nothingmatched"}).json()["articles"] == []
    assert c.get("/articles?feed=for_you&district=Lalitpur").json() == []
    assert len(c.get("/articles?feed=for_you&topic=Transport").json()) == 1


def test_no_self_approval_and_return(setup):
    c, h, _ = setup
    aid = draft(c, h["editor"]).json()["id"]
    c.post(f"/contributions/{aid}/submit", headers=h["editor"])
    decision = {"action": "publish", "reason": "Evidence checked"}
    assert c.post(f"/editorial/{aid}/decision", headers=h["editor"], json=decision).status_code == 403
    decision["action"] = "return"
    assert c.post(f"/editorial/{aid}/decision", headers=h["senior_editor"], json=decision).json()["status"] == "returned"
    assert c.post(f"/contributions/{aid}/submit", headers=h["editor"]).status_code == 200


def test_editor_review_lists_and_notice_feedback(setup):
    c, h, _ = setup
    aid = draft(c, h["reporter"], "Review queue example").json()["id"]
    c.post(f"/contributions/{aid}/submit", headers=h["reporter"])
    assert any(x["id"] == aid for x in c.get("/editorial/queue", headers=h["editor"]).json())
    assert c.post(f"/editorial/{aid}/decision", headers=h["editor"],
                  json={"action": "return", "reason": "Add a source link"}).status_code == 200
    assert any(x["id"] == aid and x["decision"] == "return"
               for x in c.get("/editorial/my-decisions", headers=h["editor"]).json())
    data = {"source": "dotm", "url": "https://dotm.gov.np/review-example",
            "title": "Original notice title", "body": "Original public notice body for review.",
            "date": "2026-12-17"}
    bid = c.post("/newsroom/notices", headers=h["reporter"], json=data).json()["id"]
    queue = c.get("/newsroom/notices/review-queue", headers=h["senior_editor"]).json()
    assert any(x["id"] == bid for x in queue)
    path = f"/newsroom/notices/{bid}"
    assert c.post(path+"/decision", headers=h["senior_editor"],
                  json={"action": "return", "note": "Please correct the notice title."}).status_code == 200
    mine = c.get("/newsroom/notices", headers=h["reporter"]).json()["items"]
    assert next(x for x in mine if x["id"] == bid)["review_note"] == "Please correct the notice title."
    assert c.put(path+"/resubmit", headers=h["reporter"],
                 json={"title": "Corrected notice title", "body": data["body"]}).json()["status"] == "pending"
    assert c.post(path+"/decision", headers=h["senior_editor"], json={"action": "publish"}).status_code == 200
    assert any(x["id"] == bid for x in c.get("/newsroom/notices/my-decisions", headers=h["senior_editor"]).json())


def test_audio_access_and_validation(setup):
    c, h, _ = setup
    aid = draft(c, h["reporter"]).json()["id"]
    route = f"/contributions/{aid}/audio"
    assert c.post(route, headers=h["reporter"], files={"file": ("fake.mp3", b"not audio")}).status_code == 422
    assert c.post(route, headers=h["editor"], files={"file": ("test.mp3", b"ID3test")}).status_code == 404
    assert c.post(route, headers=h["reporter"], files={"file": ("test.mp3", b"ID3test")}).status_code == 200
    assert c.get(f"/articles/{aid}/audio").status_code == 404
    assert c.get(f"/editorial/{aid}/audio", headers=h["editor"]).content == b"ID3test"
    c.post(f"/contributions/{aid}/submit", headers=h["reporter"])
    c.post(f"/editorial/{aid}/decision", headers=h["editor"], json={"action": "publish", "reason": "Audio and facts checked"})
    assert c.get(f"/articles/{aid}/audio").content == b"ID3test"
    assert c.post(route, headers=h["reporter"], files={"file": ("test.mp3", b"ID3replace")}).status_code == 409


def test_login_logout_and_suspension(setup):
    c, h, app = setup
    assert c.post("/auth/login", json={"email": "reporter@test.local", "password": "wrong"}).status_code == 401
    login = c.post("/auth/login", json={"email": "reporter@test.local", "password": "test-password"})
    token = {"Authorization": "Bearer " + login.json()["token"]}
    assert c.get("/contributions", headers=token).status_code == 200
    assert c.post("/auth/logout", headers=token).status_code == 200
    assert c.get("/contributions", headers=token).status_code == 401
    with app.state.sessions() as s:
        u = s.scalar(select(User).where(User.email == "reporter@test.local")); u.active = False; s.commit()
    assert c.get("/contributions", headers=h["reporter"]).status_code == 401


def test_home_importance_and_search_literal_wildcards(setup):
    c, h, app = setup
    for title, importance in [("Low priority example", 1), ("Important local story", 5)]:
        aid = draft(c, h["reporter"], title).json()["id"]
        c.post(f"/contributions/{aid}/submit", headers=h["reporter"])
        c.post(f"/editorial/{aid}/decision", headers=h["editor"], json={"action": "publish", "reason": "Evidence checked", "importance": importance})
    assert c.get("/articles").json()[0]["title"] == "Important local story"
    assert c.post("/assistant/search", json={"query": "%"}).json()["articles"] == []
    assert c.post("/assistant/search", json={"query": "   "}).status_code == 422


def test_reject_client_publication_fields_and_blank_text(setup):
    c, h, _ = setup
    data = {"title": "A sample headline", "summary": "A fictional test summary", "body": "A fictional test article with enough text",
            "district": "Kathmandu", "category": "Community", "source": "Evidence reference", "event_time": "2026-09-29"}
    assert c.post("/contributions", headers=h["reporter"], json={**data, "status": "published"}).status_code == 422
    assert c.post("/contributions", headers=h["reporter"], json={**data, "title": "     "}).status_code == 422
    assert c.post("/contributions", headers=h["reporter"], json={**data, "breaking_hours": 24}).status_code == 422


def test_local_is_exact_district_and_breaking_expires(setup):
    c, h, app = setup
    ids = []
    for title, breaking in [("An editor marked alert", 2), ("A recent regular article", 0)]:
        aid = draft(c, h["reporter"], title).json()["id"]
        ids.append(aid)
        c.post(f"/contributions/{aid}/submit", headers=h["reporter"])
        result = c.post(f"/editorial/{aid}/decision", headers=h["editor"], json={"action": "publish", "reason": "Verified for this test", "breaking_hours": breaking})
        assert result.status_code == 200
    assert len(c.get("/articles?feed=all").json()) == 2
    assert [a["id"] for a in c.get("/articles?feed=breaking").json()] == [ids[0]]
    assert c.get("/articles?feed=local").status_code == 422
    assert len(c.get("/articles?feed=local&district=kathmandu").json()) == 2
    assert c.get("/articles?feed=local&district=Lalitpur&topic=Transport").json() == []
    assert c.get("/articles?feed=local&district=%25").json() == []
    with app.state.sessions() as s:
        s.get(ArticlePresentation, ids[0]).breaking_until = int(time.time()) - 1
        s.commit()
    assert c.get("/articles?feed=breaking").json() == []
    assert not c.get(f"/articles/{ids[0]}").json()["is_breaking"]


def test_image_references_private_until_publication_and_legacy_fallback(setup):
    c, h, app = setup
    data = {"title": "An illustrated local update", "summary": "An image accompanies this test article.",
            "body": "This is a fictional article for testing image references.", "district": "Kathmandu",
            "category": "Transport", "source": "Test source reference", "event_time": "2026-09-30", "place": {"lat": 27.70, "lon": 85.32},
            "images": [{"url": "https://example.org/news.jpg", "caption": "Test credit", "alt": "Test photograph"}],
            "references": [{"url": "https://example.org/notice", "title": "Source notice"}]}
    bad = {**data, "images": [{"url": "file:///private.jpg"}]}
    assert c.post("/contributions", headers=h["reporter"], json=bad).status_code == 422
    assert c.post("/contributions", headers=h["reporter"], json={**data, "references": [{"url": "javascript:alert(1)", "title": "Unsafe"}]}).status_code == 422
    aid = c.post("/contributions", headers=h["reporter"], json=data).json()["id"]
    assert c.get(f"/articles/{aid}").status_code == 404
    assert c.get("/articles?feed=all").json() == []
    c.post(f"/contributions/{aid}/submit", headers=h["reporter"])
    c.post(f"/editorial/{aid}/decision", headers=h["editor"], json={"action": "publish", "reason": "Image and source checked"})
    article = c.get(f"/articles/{aid}").json()
    assert article["images"][0]["caption"] == "Test credit"
    assert article["references"][0]["url"] == "https://example.org/notice"
    assert c.put(f"/contributions/{aid}", headers=h["reporter"], json=data).status_code == 409
    # An older article without a presentation row still loads normally.
    with app.state.sessions() as s:
        s.delete(s.get(ArticlePresentation, aid)); s.commit()
    article = c.get(f"/articles/{aid}").json()
    assert article["images"] == [] and article["references"] == [] and not article["is_breaking"]

def test_admin_verification_and_role_change_revokes_login(setup,reg_code, role_form):
    c, h, app = setup
    with app.state.sessions() as s:
        u = User(email="manager@test.local", password=password_hash("test-password"), role="super_admin", verified=True)
        s.add(u)
        s.commit()
    def signin(email):
        return c.post("/auth/login", json={"email": email, "password": "test-password"})
    def auth(login):
        return {"Authorization": "Bearer " + login.json()["token"]}
    admin = auth(signin("manager@test.local"))
    assert draft(c, admin).status_code == 403
    assert c.get("/editorial/queue", headers=admin).status_code == 403
    assert c.get("/admin/users", headers=h["senior_editor"]).status_code == 403
    details = dict(display_name="Example writer", district="Kaski", organization="Desk")
    email = "newuser@gmail.com"
    c.headers["X-Arko-Reader"]="1"
    assert c.post("/auth/register",json=details).status_code==422
    assert c.post("/reader-auth/register",json=dict(username="newwriter",email=email,password="test-password",
                  code=reg_code(c,email,"newwriter","test-password"))).status_code==201
    assert c.post("/reader-auth/apply",**role_form("reporter")).status_code==201
    assert signin(email).status_code == 401
    def approve():
        req=c.get("/admin/applications",headers=admin).json()[0]
        assert c.post("/admin/applications/"+req["id"],headers=admin,json=dict(decision="approved",checked=True)).status_code==200
    approve()
    user = next(row for row in c.get("/admin/users", headers=admin).json() if row["email"] == email)
    path = "/admin/users/" + user["id"]
    edit = dict(**details, role="reporter", verified=True, active=True)
    assert c.patch(path, headers=h["editor"], json=edit).status_code == 403
    assert c.patch(path, headers=admin, json=edit).status_code == 200
    writer = auth(signin(email))
    assert draft(c, writer).status_code == 201
    assert c.get("/editorial/queue", headers=writer).status_code == 403
    for role in ("editor", "senior_editor", "contributor"):
        edit["role"] = role
        assert c.patch(path, headers=admin, json=edit).status_code == 409
        assert c.post("/auth/application",headers=writer,**role_form(role)).status_code==201
        approve()
        assert c.get("/contributions", headers=writer).status_code == 401
        writer = auth(signin(email))
        assert c.get("/editorial/queue", headers=writer).status_code == (403 if role == "contributor" else 200)
    edit["active"] = False
    assert c.patch(path, headers=admin, json=edit).status_code == 200
    assert signin(email).status_code == 401
    assert c.get("/contributions", headers=writer).status_code == 401
    assert c.get("/reader-config.json").json()["control"] == "/control/"
    assert c.get("/control/").status_code == 200


def test_editor_feedback_and_public_location(setup):
    c, h, app = setup
    item = draft(c, h["reporter"]).json()
    aid = item["id"]
    path = "/contributions/" + aid
    data = {key: item[key] for key in ("title", "summary", "body", "category", "event_time", "district", "source")}
    data["place"] = {"lat": 27.70, "municipality": "Kathmandu"}
    assert c.put(path, headers=h["reporter"], json=data).status_code == 422
    data["place"]["lon"] = 85.32
    assert c.put(path, headers=h["reporter"], json=data).status_code == 200
    assert c.post(path + "/submit", headers=h["reporter"]).status_code == 200
    assert c.get("/editorial/queue", headers=h["editor"]).json()[0]["author"] == "Test Reporter"
    action = f"/editorial/{aid}/decision"
    assert c.post(action, headers=h["editor"], json={"reason":"     ", "action":"publish"}).status_code == 422
    assert c.post(action, headers=h["editor"], json={"reason":"Correct district", "action":"return"}).status_code == 200
    assert c.get("/contributions", headers=h["reporter"]).json()[0]["review_note"] == "Correct district"
    assert c.put(path, headers=h["reporter"], json=data).status_code == 200
    assert c.post(path + "/submit", headers=h["reporter"]).status_code == 200
    decision = {"reason":"District verified", "action":"publish", "breaking_hours":1}
    assert c.post(action, headers=h["editor"], json=decision).status_code == 200
    assert c.post(action, headers=h["senior_editor"], json=decision).status_code == 409
    row = c.get("/reader-feed.json").json()[0]
    assert row["place"] == data["place"] and row["is_breaking"]
    assert "review_note" not in row and "author" not in row


def test_notice_reader(setup):
    import base64
    import io
    from PIL import Image, ImageDraw, ImageFont
    c, h, _ = setup
    path = "/newsroom/notices"
    assert c.get(path).status_code == 401
    assert c.get(path, headers=h["unverified"]).status_code == 403
    def post(suffix, data, role="reporter"):
        return c.post(path + suffix, headers=h[role], json=data)
    assert post("/extract", {"file": "bad"}).status_code == 422
    image = Image.new("RGB", (1150, 200), "white")
    ImageDraw.Draw(image).text((50, 50), "PUBLIC NOTICE 123", font=ImageFont.load_default(size=75), fill="black")
    for fmt in ("PNG", "PDF"):
        output = io.BytesIO()
        image.save(output, fmt)
        r = post("/extract", {"file": base64.b64encode(output.getvalue()).decode()})
        assert "NOTICE" in r.json()["body"].upper(), r.text
    raw = "सरकारी सूचना\nनयाँ जानकारी यहाँ हेर्नुहोस्"
    d = post("/extract", {"text": raw}).json()
    assert d["body"] == raw
    d.update(source="dotm", date="2026-12-17", url="https://dotm.gov.np@example.org/post")
    assert post("", d).status_code == 422
    d["url"] = "https://dotm.gov.np/example"
    bid = post("", d).json()["id"]
    assert post("", d).status_code == 409
    assert not any(x["id"] == bid for x in c.get("/notices.json").json())
    route = "/" + bid + "/decision"
    assert post(route, {"action": "publish"}, "editor").status_code == 403
    assert post(route, {"action": "publish"}, "senior_editor").status_code == 200
    assert post(route, {"action": "reject"}, "senior_editor").status_code == 409
    record = next(x for x in c.get("/notices.json").json() if x["id"] == bid)
    assert record["bodyNe"] == raw and "author" not in record
    d.update(source="argha-passport", url="https://daoarghakhanchi.moha.gov.np/other")
    bid = post("", d, "editor").json()["id"]
    assert post("/" + bid + "/decision", {"action":"publish"}, "editor").status_code == 403


def test_notice_discovery(setup, monkeypatch):
    from news_api import source_check as mod
    from news_api import notices
    c, h, _ = setup
    fetches = []
    def fetch(url, limit):
        fetches.append(url)
        if url.endswith("/robots.txt"):
            return b"User-agent: *\nDisallow: /private"
        if url.endswith("/page/notice"):
            return b"""<table><tr><td>
            <a href="/post/one"><h6>Notice</h6></a>
            <a href="/post/one"><h6>Notice</h6></a>
            <a href="https://other.example/post/no"><h6>Reject</h6></a>
            </td></tr></table>"""
        if url.endswith("/post/one"):
            return '<div class="page_content"><img src="/images/cache/सूचना.jpg"></div>'.encode()
        assert url.startswith("https://daoarghakhanchi.moha.gov.np/images/cache/")
        return b"\xff\xd8test"
    monkeypatch.setattr(mod, "fetch", fetch)
    monkeypatch.setattr(mod, "sleep", lambda _: None)
    monkeypatch.setattr(notices, "parse_document", lambda _: "Test notice content")
    path = "/newsroom/notices/check"
    params = {"source": mod.DISTRICT}
    assert c.get(path, params=params).status_code == 401
    def read(**kwargs):
        return c.get(path, params={**params, **kwargs}, headers=h["editor"])
    assert read(source="unknown").status_code == 422
    rows = read().json()
    assert len(rows) == 1
    assert read(link="https://other.example/post/no").status_code == 422
    assert len(fetches) == 2
    assert read(link=rows[0]["url"]).json()["body"] == "Test notice content"
    assert read().json() == rows and len(fetches) == 4
    assert all(n["url"] != rows[0]["url"] for n in c.get("/notices.json").json())


def test_monitor_baseline_alerts_and_access(setup, monkeypatch):
    from news_api import notice_watch as watch
    c, h, app = setup
    url = "/newsroom/notices/watch"
    key = "argha-passport"
    monkeypatch.setattr(watch, "INDEXES", {key: watch.INDEXES[key]})
    rows = [{"title":"Old", "url":"https://daoarghakhanchi.moha.gov.np/post/old"}]
    monkeypatch.setattr(watch, "discover", lambda k: rows[:])
    assert c.get(url).status_code == 401
    assert c.get(url, headers=h["unverified"]).status_code == 403
    assert c.post(url+"/schedule?enabled=true", headers=h["reporter"]).status_code == 403
    def site():
        return c.get(url, headers=h["reporter"]).json()["sites"][0]
    assert c.post(url+"/schedule?enabled=true", headers=h["editor"]).status_code == 200
    for _ in range(100):
        if site()["success"]:
            break
        time.sleep(.02)
    assert site()["latest"] == rows and site()["alerts"] == []
    assert c.post(url+"/schedule?enabled=false", headers=h["editor"]).status_code == 200
    monitor = app.state.monitor
    rows.append({"title":"Later", "url":"https://daoarghakhanchi.moha.gov.np/post/later"})
    for _ in range(2):
        monitor.scan(key, monitor.state()[key])
    assert [x["title"] for x in site()["alerts"]] == ["Later"]
    assert not any(n["title"]=="Later" for n in c.get("/notices.json").json())
    def broken(k):
        raise ValueError()
    monkeypatch.setattr(watch, "discover", broken)
    monitor.scan(key, monitor.state()[key])
    assert site()["failed"] and site()["latest"] == rows
    assert len(site()["alerts"]) == 1



def test_photo_placement_scope_and_opens(setup):
    import base64
    from io import BytesIO
    from PIL import Image
    c,h,_ = setup
    stream = BytesIO()
    Image.new("RGB", (32, 24), "navy").save(stream, format="JPEG")
    url = "data:image/jpeg;base64," + base64.b64encode(stream.getvalue()).decode()
    data = dict(title="भर्ना अभियान", summary="School admissions are open", body="First paragraph here.\n\nSecond paragraph here.",
                place={"lat": 28.21, "lon": 83.985}, district="Kaski", category="Education", source="Test source", language="ne",
                images=[dict(url=url, after=1), dict(url=url, after=0)])
    def create(**kw):
        return c.post("/contributions",headers=h["reporter"], json={**data,**kw})
    for bad in [[dict(url=url,after=3)], [dict(url=url,after=0)]*2, [dict(url=url[:-12]+"...",after=1)]]:
        assert create(images=bad).status_code==422
    article = create().json()
    aid = article["id"]
    assert [im["after"] for im in article["images"]]==[0,1]
    assert article["event_time"].endswith("NPT")
    photo = article["images"][1]["url"]
    assert c.get(photo).status_code==401
    assert c.get(photo,headers=h["editor"]).status_code==403
    assert c.get(photo,headers=h["reporter"]).headers["content-type"]=="image/jpeg"
    assert create(images=article["images"]).status_code==422
    view = "/story-opens/"+aid
    hdr = {"X-Arko-Reader":"1"}
    assert c.post(view,headers=hdr).status_code==404
    path="/contributions/"+aid
    update=c.put(path,headers=h["reporter"],json={**data,"event_time":"altered","images":article["images"][1:]})
    assert update.json()["event_time"]==article["event_time"]
    assert c.get(article["images"][0]["url"],headers=h["reporter"]).status_code==404
    assert c.post(path+"/submit",headers=h["reporter"]).status_code==200
    assert c.get(photo,headers=h["editor"]).status_code==200
    decision=dict(action="publish",reason="Sources checked")
    assert c.post(f"/editorial/{aid}/decision",json=decision,headers=h["editor"]).status_code==200
    assert c.get(photo).status_code==200
    assert c.post("/assistant/search",json={"query":"bharna"}).json()["articles"][0]["id"]==aid
    assert c.post(view,headers=hdr).status_code==200
    assert c.get("/story-opens").json()=={aid:1}
    assert c.get("/reader-feed.json").json()[0]["images"][0]["after"]==1
    for scope in ("national","international"):
        item=create(scope=scope,district="",images=[]).json()
        key=item["id"]
        c.post(f"/contributions/{key}/submit",headers=h["reporter"])
        path=f"/editorial/{key}/decision"
        assert c.post(path,json={**decision,"scope":scope},headers=h["editor"]).status_code==403
        assert c.post(path,json=decision,headers=h["editor"]).status_code==422
        assert c.post(path,json={**decision,"scope":scope},headers=h["senior_editor"]).status_code==200
        assert c.get("/articles?feed="+scope).json()[0]["id"]==key
    assert len(c.get("/articles?feed=local&district=Kaski").json())==1

def test_community_notices(setup, reg_code):
    from io import BytesIO
    from PIL import Image
    c,h,app=setup
    path="/reader-auth/notices"
    headers={"X-Arko-Reader":"1"}
    fields=dict(title="भर्ना खुल्यो",body="Admissions open for this year.",district="Kaski",category="Education")
    def send(data,files=None):
        return c.post(path,headers=headers,data=data,files=files)
    assert send(fields).status_code==401
    user=dict(username="sampleboard",email="sampleboard@gmail.com",password="sample-password")
    code=reg_code(c,user["email"],user["username"],user["password"])
    assert c.post("/reader-auth/register",headers=headers,json={**user,"code":code}).status_code==201
    assert send(fields).status_code==422
    fields.update(accepted="yes", terms_version="notice-1.0", terms_language="ne")
    assert send({**fields,"terms_version":"notice-0"}).status_code==412
    assert send({**fields,"district":"Unknown district"}).status_code==422
    assert send({**fields,"category":"Federal"}).status_code==422
    assert send(fields,{"attachment":("bad.pdf",b"broken")}).status_code==422
    assert send(fields,{"attachment":("large.png",b"x"*(5242881))}).status_code==413
    stream=BytesIO()
    Image.new("RGB",(25,25),"green").save(stream,"PDF")
    response=send(fields,{"attachment":("test.pdf",stream.getvalue())})
    assert response.status_code==201,response.text
    assert send(fields).status_code==409
    key=response.json()["id"]
    from news_api.main import AgreementAcceptance
    with app.state.sessions() as session:
        receipt=session.get(AgreementAcceptance,key).receipt
        assert receipt["text"]==c.get("/agreements/notice/ne").json()["text"]
    desk="/newsroom/notices/"+key
    public="/notice-files/"+key
    assert c.get(public).status_code==404
    assert not any(item["id"]==key for item in c.get("/notices.json").json())
    assert c.get(desk+"/attachment",headers=h["reporter"]).status_code==403
    assert c.get(desk+"/attachment",headers=h["editor"]).content==stream.getvalue()
    assert c.post(desk+"/decision",headers=h["editor"],json={"action":"publish"}).status_code==200
    notice=next(item for item in c.get("/notices.json").json() if item["id"]==key)
    assert notice["community"] and notice["district"]=="Kaski" and notice["topic"]=="Education"
    assert c.get(public).content==stream.getvalue()
    assert "attachment;" in c.get(public).headers["content-disposition"]
    assert send({**fields,"title":"No file attached"}).status_code==201
    key=send({**fields,"title":"Reject me"},{"attachment":("test.pdf",stream.getvalue())}).json()["id"]
    assert c.post("/newsroom/notices/"+key+"/decision",headers=h["editor"],json={"action":"reject","note":"Source could not be verified"}).status_code==200
    from news_api.main import Bulletin
    with app.state.sessions() as session:
        assert session.get(Bulletin,key).data["review_note"]=="Source could not be verified"
    assert c.get("/notice-files/"+key).status_code==404


def test_private_posters(setup):
    import json
    from io import BytesIO
    from PIL import Image

    c, h, app = setup
    path = "/posters/everest/portrait"
    user = h["editor"]
    other = h["senior_editor"]
    assert c.get(path).status_code == 401
    for role in ("reporter", "unverified"):
        assert c.get(path, headers=h[role]).status_code == 403
    aid = draft(c, h["reporter"]).json()["id"]
    new = f"/posters/{aid}/portrait"
    assert c.get(new, headers=user).status_code == 404
    assert c.post(f"/contributions/{aid}/submit", headers=h["reporter"]).status_code == 200
    assert c.get(new, headers=user).status_code == 200
    assert c.get("/posters/everest/square", headers=user).status_code == 422
    fields = dict(headline="समाचार", summary="", location="Kathmandu", date="2026-12-20",
                  credit="", photo=0, size=74, lift=24, zoom=100, x=42, y=5, watermark=26)
    buf = BytesIO()
    Image.new("RGB", (1080, 1920), "teal").save(buf, "PNG")

    def save(url=path, raw=buf.getvalue()):
        return c.put(url, headers=user, data={"settings": json.dumps(fields)},
                     files={"image": ("poster.png", raw, "image/png")})

    assert save(raw=b"invalid").status_code == 422
    assert save("/posters/everest/landscape").status_code == 422
    assert save().status_code == 200
    fields["headline"] = "Updated"
    assert save().status_code == 200
    assert c.get(path, headers=user).json()["settings"] == {**fields, "styles": []}
    fields["styles"] = [{"start": 0, "end": 3, "color": "#ffcb61", "highlight": None, "bold": True}]
    assert save().status_code == 200
    assert c.get(path, headers=user).json()["settings"]["styles"] == fields["styles"]
    fields["styles"][0]["end"] = 300
    assert save().status_code == 422
    assert c.get(path, headers=other).json()["settings"] is None
    assert c.get(path + "/png", headers=other).status_code == 404
    png = c.get(path + "/png", headers=user)
    assert Image.open(BytesIO(png.content)).size == (1080, 1920)
    assert c.get("/posters/everest/landscape", headers=user).json()["settings"] is None


def test_public_directory_is_separate_from_published_notices(setup):
    from urllib.parse import urlsplit
    from news_api.main import OfficeLink

    client, _, app = setup
    assert client.get("/notices.json").json() == []
    rows = client.get("/office-links.json").json()
    assert len({r[5] for r in rows}) == len(rows)
    assert all(urlsplit(r[5]).hostname.endswith(".gov.np") for r in rows)
    local = [r for r in rows if r[2] == "Local"]
    assert len(local) == 753
    districts = {r[4] for r in local}
    assert len(districts) == 77
    assert {r[4] for r in rows if r[5].startswith("https://dao") and ".moha." in r[5]} == districts
    with app.state.sessions() as db:
        db.add(OfficeLink(name="Example", nepali="Example", level="Central", district="",
                          province="", url="https://example.gov.np/", kind=-1))
        db.commit()
    assert any(r[0] == "Example" for r in client.get("/office-links.json").json())
    assert client.get("/notices.json").json() == []


def test_local_reporting_and_direct_publish(setup):
    from news_api.coverage import boundaries
    c, h, _ = setup
    assert len({area[5] for area in boundaries()}) == 77
    loc = {"lat": 27.96002, "lon": 83.12001}
    story = dict(title="Sandhikharka city news", summary="Local reporting test",
                 category="Education", body="A local test story about a public event.",
                 district="Kathmandu", ward="9", source="School notice", place=loc)
    def create(role, action="publish", **changes):
        return c.post("/contributions?action="+action, headers=h[role], json={**story, **changes})
    assert c.post("/newsroom/location", json=loc).status_code == 401
    assert c.post("/newsroom/location", json={"lat": 0, "lon": 0}, headers=h["editor"]).status_code == 422
    assert create("contributor").status_code == 403
    assert create("editor", place=None).status_code == 422
    assert create("contributor", "submit", place=None).status_code == 422
    saved = create("contributor", "draft", place=None).json()
    assert saved["status"] == "draft" and not saved["district"]
    url = "/contributions/" + saved["id"]
    assert c.post(url+"/submit", headers=h["contributor"]).status_code == 422
    assert c.post(url+"/publish", headers=h["editor"]).status_code == 404
    assert c.put(url+"?action=submit", headers=h["contributor"], json=story).json()["status"] == "submitted"
    assert not c.get("/reader-feed.json").json()
    assert c.post("/editorial/"+saved["id"]+"/decision", headers=h["editor"],
                  json={"action":"publish", "reason":"Verified location"}).status_code == 200
    item = create("editor").json()
    assert item["district"] == "Arghakhanchi" and not item["ward"]
    assert item["place"] == dict(lat=27.96, lon=83.12, municipality="Sandhikharka")
    assert item["status"] == "published" and len(c.get("/reader-feed.json").json()) == 2
    assert not c.get("/editorial/queue", headers=h["editor"]).json()
    assert c.post("/contributions/"+item["id"]+"/publish", headers=h["editor"]).status_code == 409
    assert any(x["id"] == item["id"] for x in c.get("/editorial/my-decisions", headers=h["editor"]).json())
    for scope in ["national", "international"]:
        assert create("editor", scope=scope).status_code == 403
        wide = create("senior_editor", scope=scope, place=None).json()
        assert not wide["place"] and not wide["district"] and wide["status"] == "published"
    pending = create("editor", "submit").json()
    assert c.post("/contributions/"+pending["id"]+"/publish", headers=h["editor"]).json()["status"] == "published"


def test_staff_notices_and_permissions(setup):
    from io import BytesIO
    from PIL import Image
    import base64
    c,h,_ = setup
    path = "/newsroom/notices"
    buf = BytesIO()
    Image.new("RGB", (12,12), "black").save(buf, "PNG")
    item = {"title":"School update", "body":"A test notice from a school", "topic":"Education",
            "place":{"lat":28.21,"lon":83.985}, "attachment":base64.b64encode(buf.getvalue()).decode()}
    def local(role, action="submit", **extra):
        return c.post(path+"/local?action="+action, json={**item, **extra}, headers=h[role])
    assert local("contributor","publish").status_code == 403
    assert local("contributor",district="Kathmandu").status_code == 422
    assert local("editor","publish",place=None).status_code == 422
    pending = local("contributor").json()
    bid = pending["id"]
    assert pending["status"] == "pending" and not c.get("/notices.json").json()
    assert c.get("/notice-files/"+bid).status_code == 404
    assert c.post(path+"/"+bid+"/publish",headers=h["editor"]).status_code == 404
    assert c.post(path+"/"+bid+"/decision",headers=h["editor"],json={"action":"publish"}).status_code == 200
    assert c.get("/notice-files/"+bid).content == buf.getvalue()
    assert local("editor","publish",title="Second notice").json()["status"] == "published"
    assert local("editor","publish",title="Second notice").status_code == 409
    public = c.get("/notices.json").json()
    assert len(public) == 2
    assert all(n["district"]=="Kaski" and n["municipality"]=="Pokhara" and "lat" not in n and "place" not in n for n in public)
    data = dict(source="dotm",date="2026-12-24",title="Office notice",body="Official transport notice",url="https://dotm.gov.np/test-post")
    assert c.post(path+"?action=publish",json=data,headers=h["editor"]).status_code == 403
    assert c.post(path+"?action=publish",json=data,headers=h["senior_editor"]).json()["status"] == "published"
    data.update(source="argha-passport",url="https://daoarghakhanchi.moha.gov.np/post/local-test")
    assert c.post(path+"?action=publish",json=data,headers=h["contributor"]).status_code == 403
    assert c.post(path+"?action=publish",json=data,headers=h["editor"]).json()["status"] == "published"
    assert any(n["district"]=="Arghakhanchi" for n in c.get("/notices.json").json())
