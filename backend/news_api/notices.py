"""Editorial imports and moderated community submissions. Only the source checker can retrieve fixed public listings."""
from .bulk_notices import cutoff, can_publish
from .coverage import Point, locate
from io import BytesIO
import base64
import hashlib
import time
from uuid import uuid4
from .editor_documents import validate_upload
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from threading import BoundedSemaphore
from typing import Literal
from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, Form, File, UploadFile, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

slots = BoundedSemaphore(2)


class Import(BaseModel):
    text: str = Field("", max_length=30000)
    file: str = Field("", max_length=7000000)


class Draft(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    source: str
    url: str = Field(max_length=1200)
    title: str = Field(min_length=3, max_length=240)
    body: str = Field(min_length=10, max_length=20000)
    ne: str = Field("", max_length=240)
    bodyNe: str = Field("", max_length=20000)
    date: str
    deadline: str = ""


class Decision(BaseModel):
    action: Literal["publish", "return", "reject"]
    note: str = Field("", max_length=2000)


class LocalNotice(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    title: str = Field(min_length=3, max_length=240)
    body: str = Field(min_length=10, max_length=20000)
    topic: Literal["Education", "Jobs", "Health", "Agriculture", "Community", "Services", "Procurement", "Other"]
    place: Point
    attachment: str = Field("", max_length=7000000)


class Revision(BaseModel):
    title: str = Field(min_length=3, max_length=240)
    body: str = Field(min_length=10, max_length=20000)


def parse_document(encoded):
    if not slots.acquire(blocking=False):
        raise HTTPException(429, "Both readers are busy. Try again shortly.")
    try:
        data = base64.b64decode(encoded, validate=True)
        if len(data) > 5 * 1024 * 1024:
            raise ValueError()
        result = subprocess.run([sys.executable, "-I", str(Path(__file__).with_name("read_document.py"))],
                                input=data, capture_output=True, timeout=35, check=True)
        return result.stdout.decode("utf8", "ignore")
    except (ValueError, OSError, subprocess.SubprocessError):
        raise HTTPException(422, "Use a clear PNG, JPG or unlocked PDF up to 6 pages and 5 MB, or paste the text.")
    finally:
        slots.release()


def mount_notices(app, db, contributor, editor, Bulletin, portal, NoticeState, registered_user, NoticeAttachment,
                  AgreementAcceptance, notice_agreement):
    sources = {n["id"]: n for n in json.loads((portal / "notice-sources.json").read_text("utf8"))}
    edition = []  # Sample and collector entries are never published automatically.
    path = "/newsroom/notices"

    from .source_check import SourceCheck
    checker = SourceCheck()
    from .notice_watch import mount_watch
    mount_watch(app, db, contributor, editor, Bulletin, NoticeState, sources, edition)

    districts = json.loads((portal / "areas.json").read_text("utf8"))["provinces"]

    def save_notice(s, u, data, key, action, file=None):
        direct = action == "publish"
        if direct and not can_publish(u, data["level"]):
            raise HTTPException(403, "Send this notice for editorial review instead.")
        b = Bulletin(id=str(uuid4()), author=u.id, data=data, source_key=key,
                     reviewer=u.id if direct else None, status="published" if direct else "pending")
        s.add(b)
        try:
            s.flush()
            if file:
                s.add(NoticeAttachment(bulletin_id=b.id, mime=file[0], content=file[1]))
            s.commit()
        except IntegrityError:
            s.rollback()
            raise HTTPException(409, "This notice is already submitted.")
        return {"id": b.id, "status": b.status}

    @app.post(path + "/local", status_code=201)
    def local_notice(d: LocalNotice, action: Literal["submit", "publish"] = "submit",
                     u=Depends(contributor), s=Depends(db)):
        area = locate(d.place.lat, d.place.lon)
        day = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 20700))
        data = dict(community=True, office="Local desk", topic=d.topic, district=area["district"],
                    province=area["province"], municipality=area["municipality"], ward="",
                    level="Municipality" if area["municipality"] else "District",
                    title=d.title, ne=d.title, body=d.body, bodyNe=d.body, url="",
                    date=day, dateLabel=day, deadline="", attachment=bool(d.attachment))
        file = None
        if d.attachment:
            try:
                raw = base64.b64decode(d.attachment, validate=True)
            except ValueError:
                raise HTTPException(422, "Choose a valid PDF, PNG or JPEG attachment.")
            file = validate_upload(UploadFile(file=BytesIO(raw)), allow_pdf=True)
        key = hashlib.sha256(json.dumps([area["district"], area["municipality"], day, d.title, d.body]).encode()).hexdigest()
        return save_notice(s, u, data, "local:"+key, action, file)

    @app.post("/reader-auth/notices", status_code=201)
    def community_notice(title: str = Form(...), body: str = Form(...), district: str = Form(...),
                         category: Literal["Education", "Jobs", "Health", "Agriculture", "Community",
                                           "Services", "Procurement", "Other"] = Form(...),
                         attachment: UploadFile | None = File(None), agreement=Depends(notice_agreement),
                         u=Depends(registered_user), s=Depends(db)):
        title, body = title.strip(), body.strip()
        if district not in districts or not (3 <= len(title) <= 240 and 10 <= len(body) <= 20000):
            raise HTTPException(422, "Check topic, summary and district")
        day = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 20700))
        bid = str(uuid4())
        key = hashlib.sha256(json.dumps([u.id, district, title, body]).encode()).hexdigest()
        data = dict(community=True, office="Community", level="District", district=district,
                    province=districts[district], municipality="", ward="", topic=category,
                    title=title, ne=title, body=body, bodyNe=body, date=day, dateLabel=day,
                    deadline="", url="", attachment=bool(attachment))
        upload = validate_upload(attachment, allow_pdf=True) if attachment else None
        s.add(Bulletin(id=bid, author=u.id, data=data, source_key="community:"+key))
        s.add(AgreementAcceptance(submission_id=bid, account_id=u.id, receipt=agreement))
        try:
            s.flush()
            if upload:
                s.add(NoticeAttachment(bulletin_id=bid, mime=upload[0], content=upload[1]))
            s.commit()
        except IntegrityError:
            s.rollback()
            raise HTTPException(409, "Already submitted")
        return {"id": bid, "status": "pending"}

    def download(bid, status, s):
        notice = s.get(Bulletin, bid)
        if not notice or notice.status != status or not notice.data.get("attachment"):
            raise HTTPException(404, "No attachment")
        file = s.get(NoticeAttachment, bid)
        if not file:
            raise HTTPException(404, "No attachment")
        ext = {"application/pdf":"pdf", "image/jpeg":"jpg", "image/png":"png"}[file.mime]
        return Response(file.content, media_type=file.mime, headers={
            "Content-Disposition": f'attachment; filename="notice.{ext}"',
            "Cache-Control":"private, no-store", "X-Content-Type-Options":"nosniff",
            "Content-Security-Policy":"default-src 'none'; sandbox"})

    @app.get("/notice-files/{bid}")
    def published_file(bid: str, s=Depends(db)):
        return download(bid, "published", s)

    @app.get(path + "/{bid}/attachment")
    def review_file(bid: str, u=Depends(editor), s=Depends(db)):
        return download(bid, "pending", s)

    @app.get(path + "/check")
    def check(source: str, link: str = "", u=Depends(contributor), s=Depends(db)):
        result = checker.check(source, link, parse_document)
        if link:
            return result
        known = {n["url"].rstrip("/") for n in edition}
        known.update(s.scalars(select(Bulletin.source_key).where(Bulletin.source_key.is_not(None))))
        return [n for n in result if n["url"].rstrip("/") not in known]

    @app.get("/notices.json")
    def board(s=Depends(db)):
        items = s.scalars(select(Bulletin).where(Bulletin.status == "published", Bulletin.reviewer.is_not(None)))
        first=cutoff()
        return sorted([dict(b.data, id=b.id) for b in items if not b.data.get("collector") or b.data["date"]>=first], key=lambda n: n["date"], reverse=True)

    @app.get(path)
    def desk(u=Depends(contributor), s=Depends(db)):
        query = select(Bulletin)
        if u.role not in ("editor", "senior_editor"):
            query = query.where(Bulletin.author == u.id)
        items = [dict(b.data, id=b.id, status=b.status,
                      reviewer=b.reviewer, author=b.author, own=b.author == u.id,
                      canReview=b.author != u.id and b.status == "pending" and
                      (u.role == "senior_editor" or (u.role == "editor" and b.data["level"] != "Federal")))
                 for b in s.scalars(query)]
        return {"sources": list(sources.values()), "items": sorted(items, key=lambda n: n["status"] != "pending")}

    @app.get(path + "/review-queue")
    def review_queue(u=Depends(editor), s=Depends(db)):
        items = []
        for b in s.scalars(select(Bulletin).where(Bulletin.status == "pending")):
            item = dict(b.data, id=b.id, status=b.status, author=b.author,
                        own=b.author == u.id,
                        canReview=b.author != u.id and
                        (u.role == "senior_editor" or b.data["level"] != "Federal"))
            items.append(item)
        return items

    @app.get(path + "/my-decisions")
    def my_decisions(u=Depends(editor), s=Depends(db)):
        return [dict(b.data, id=b.id, status=b.status, reviewer=b.reviewer)
                for b in s.scalars(select(Bulletin).where(Bulletin.reviewer == u.id,
                                  Bulletin.status.in_(["published", "returned", "rejected"])).limit(100))]

    @app.post(path + "/extract")
    def extract(inp: Import, u=Depends(contributor)):
        raw = parse_document(inp.file) if inp.file else inp.text
        lines = [" ".join(line.split()) for line in raw.replace("\x00", "").splitlines() if line.strip()]
        body = "\n".join(lines)
        if len(body) < 10 or len(body) > 20000:
            raise HTTPException(422, "Paste the relevant notice text, between 10 and 20,000 characters.")
        return {"title": lines[0][:200], "body": body}

    @app.post(path)
    def submit(d: Draft, action: Literal["submit", "publish"] = "submit",
               u=Depends(contributor), s=Depends(db)):
        src = sources.get(d.source)
        try:
            link = urlsplit(d.url)
            if (not src or link.scheme != "https" or link.netloc != urlsplit(src["url"]).netloc
                    or d.url.rstrip("/") == src["url"].rstrip("/") or not link.path.strip("/") or re.search(r"[\s\\\x00-\x1f]", d.url)):
                raise ValueError()
            for day in filter(None, [d.date, d.deadline]):
                if date.fromisoformat(day).isoformat() != day or not 1900 <= int(day[:4]) <= 2100:
                    raise ValueError()
            if not d.date or (d.deadline and d.deadline < d.date):
                raise ValueError()
        except ValueError:
            raise HTTPException(422, "Check the official HTTPS notice link and Gregorian dates (YYYY-MM-DD).")
        data = {**src, **d.model_dump(exclude={"source"}), "dateLabel": d.date,
                "ne": d.ne or d.title, "bodyNe": d.bodyNe or d.body}
        data.pop("id")
        key = link._replace(fragment="").geturl().rstrip("/")
        if any(n["url"].rstrip("/") == key for n in edition):
            raise HTTPException(409, "Already listed. Use a new notice’s exact link.")
        return save_notice(s, u, data, key, action)

    @app.post(path + "/{bid}/publish")
    def publish_own(bid: str, u=Depends(editor), s=Depends(db)):
        b = s.get(Bulletin, bid, with_for_update=True)
        if not b or b.author != u.id:
            raise HTTPException(404, "Notice unavailable")
        if not can_publish(u, b.data["level"]):
            raise HTTPException(403, "A senior editor must publish federal notices.")
        if b.status != "pending" or (b.data.get("collector") and b.data["date"] < cutoff()):
            raise HTTPException(409, "Notice already reviewed or expired.")
        b.reviewer, b.status = u.id, "published"
        s.commit()
        return {"id": bid, "status": "published"}

    @app.put(path + "/{bid}/resubmit")
    def resubmit(bid: str, d: Revision, u=Depends(contributor), s=Depends(db)):
        b = s.get(Bulletin, bid)
        if not b or b.author != u.id:
            raise HTTPException(404, "Notice unavailable")
        if b.status != "returned":
            raise HTTPException(409, "Only a returned notice can be revised")
        b.data = {**b.data, "title": d.title.strip(), "body": d.body.strip(),
                  "ne": d.title.strip(), "bodyNe": d.body.strip(), "review_note": ""}
        b.status = "pending"
        b.reviewer = None
        s.commit()
        return {"id": b.id, "status": b.status}

    @app.post(path + "/{bid}/decision")
    def decide(bid: str, d: Decision, u=Depends(editor), s=Depends(db)):
        b = s.get(Bulletin, bid)
        if not b:
            raise HTTPException(404, "Notice unavailable")
        if b.status != "pending":
            raise HTTPException(409, "Already reviewed")
        if d.action == "publish" and b.data.get("collector") and b.data["date"]<cutoff():
            raise HTTPException(409,"Imported notice expired")
        if u.id == b.author or (b.data["level"] == "Federal" and u.role != "senior_editor"):
            raise HTTPException(403, "An independent editor is required. Federal notices require a senior editor.")
        if d.action in ("return", "reject") and len(d.note.strip()) < 5:
            raise HTTPException(422, "Explain the changes or rejection to the contributor")
        values = {"status": {"publish": "published", "return": "returned", "reject": "rejected"}[d.action], "reviewer": u.id}
        if d.action in ("return", "reject"):
            b.data = {**b.data, "review_note": d.note.strip()}
        if d.action == "reject":
            values["source_key"] = None
        result = s.execute(update(Bulletin).where(Bulletin.id == bid, Bulletin.status == "pending").values(**values))
        if result.rowcount != 1:
            raise HTTPException(409, "Already reviewed")
        if d.action == "reject" and b.data.get("attachment"):
            s.query(NoticeAttachment).filter_by(bulletin_id=bid).delete()
        s.commit()
        return {"status": values["status"]}
