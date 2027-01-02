from collections import deque
from threading import Lock
from . import email_codes, google_signin
from .coverage import Point, locate
import base64
from io import BytesIO
from PIL import Image, ImageOps
import hashlib
import json
from .editor_documents import seal, vault
import hmac
import os
import secrets
import re
import time
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import File, Form, Request, Response, Depends, FastAPI, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator
from sqlalchemy import LargeBinary, Boolean, ForeignKey, Integer, String, Text, JSON, create_engine, select, or_, func, delete, update as sql_update, Float
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: str(uuid4()))
    email: Mapped[str] = mapped_column(unique=True)
    password: Mapped[str]
    role: Mapped[str]
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


# Reader identities are separate from the privileged newsroom user directory.
class ReaderAccount(Base):
    __tablename__ = "reader_accounts"
    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: str(uuid4()))
    email: Mapped[str] = mapped_column(unique=True)
    password: Mapped[str]


class ReaderSession(Base):
    __tablename__ = "reader_sessions"
    digest: Mapped[str] = mapped_column(primary_key=True)
    reader_id: Mapped[str] = mapped_column(ForeignKey("reader_accounts.id"))
    expires: Mapped[int]


class ReaderBlock(Base):
    __tablename__ = "reader_blocks"
    reader_id: Mapped[str] = mapped_column(primary_key=True)


class SignupOptions(Base):
    __tablename__ = "signup_options"
    id: Mapped[int] = mapped_column(primary_key=True)
    readers: Mapped[bool]
    applications: Mapped[bool]


class SignupInput(BaseModel):
    readers: bool
    applications: bool


class AccountName(Base):
    __tablename__ = "account_names"
    email: Mapped[str] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(unique=True)
    mailbox: Mapped[str] = mapped_column(unique=True)


def mailbox_key(email):
    local, _, domain = email.lower().partition("@")
    if domain in ("gmail.com", "googlemail.com"):
        return local.split("+")[0].replace(".", "") + "@gmail.com"
    return email.lower()


def sync_names(s):
    # Reserve existing staff names first, including accounts created by bootstrap.
    if not any(s.scalar(select(model.email).where(~model.email.in_(select(AccountName.email))).limit(1))
               for model in (User, ReaderAccount)):
        return
    existing = list(s.scalars(select(AccountName)))
    emails = {x.email for x in existing}
    names = {x.username for x in existing}
    keys = {x.mailbox for x in existing}
    for model in (User, ReaderAccount):
        for email in s.scalars(select(model.email).where(~model.email.in_(select(AccountName.email))).order_by(model.email)):
            if email in emails:
                continue
            base = email.partition("@")[0].lower()
            name = base
            while name in names:
                name = base + "_" + secrets.token_hex(3)
            key = mailbox_key(email)
            s.add(AccountName(email=email, username=name, mailbox=key if key not in keys else "legacy:" + email))
            emails.add(email)
            keys.add(key)
            names.add(name)
    s.flush()


class AccessRequest(Base):
    __tablename__ = "access_requests"
    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: str(uuid4()))
    email: Mapped[str] = mapped_column(unique=True)
    account_id: Mapped[str]
    current_role: Mapped[str]
    role: Mapped[str]
    display_name: Mapped[str]
    district: Mapped[str]
    organization: Mapped[str]
    experience: Mapped[str]
    status: Mapped[str] = mapped_column(default="pending")
    note: Mapped[str] = mapped_column(default="")
    reviewer: Mapped[str] = mapped_column(default="")
    created: Mapped[int] = mapped_column(default=lambda: int(time.time()))


class EditorEvidence(Base):
    __tablename__ = "editor_evidence"
    request_id: Mapped[str] = mapped_column(primary_key=True)
    details: Mapped[bytes] = mapped_column(LargeBinary)
    photo: Mapped[bytes | None] = mapped_column(LargeBinary)
    agreement: Mapped[bytes] = mapped_column(LargeBinary)


class ReviewAccess(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    decision: Literal["approved", "rejected"]
    checked: bool = False
    note: str = Field(default="", max_length=500)



class GoogleLink(Base):
    __tablename__ = "google_links"
    subject: Mapped[str] = mapped_column(primary_key=True)
    account_id: Mapped[str] = mapped_column(unique=True)


class GoogleAttempt(Base):
    __tablename__ = "google_attempts"
    digest: Mapped[str] = mapped_column(primary_key=True)
    nonce: Mapped[str]
    audience: Mapped[str]
    expires: Mapped[int]
    subject: Mapped[str | None]
    email: Mapped[str | None]
    target: Mapped[str | None]


class GoogleCredential(BaseModel):
    model_config = ConfigDict(extra="forbid")
    credential: str = Field(min_length=1, max_length=8192)


class GoogleFinish(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str | None = Field(default=None, max_length=32)
    password: str | None = Field(default=None, max_length=256)


class WebLogin(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=256)


class ReaderAddress(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    username: str = Field(min_length=3, max_length=32)
    email: str = Field(min_length=3, max_length=254)


    @field_validator("username")
    @classmethod
    def name(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,31}", value):
            raise ValueError("Invalid username")
        return value

    @field_validator("email")
    @classmethod
    def email_address(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(r"[a-z0-9]+(?:[.][a-z0-9]+)*@gmail[.]com", value):
            raise ValueError("Use a Gmail address")
        return value


class ReaderCredentials(ReaderAddress):
    password: str = Field(min_length=12, max_length=256)
    code: str = Field(pattern=r"^[0-9]{6}$")


class EmailCode(Base):
    __tablename__ = "email_verification"
    key: Mapped[str] = mapped_column(primary_key=True)
    digest: Mapped[str]
    sent: Mapped[int]
    tries: Mapped[int]
    window: Mapped[int]
    count: Mapped[int]


class MailAddress(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    email: str = Field(min_length=3, max_length=254)

    @field_validator("email")
    @classmethod
    def normalize(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(r"[a-z0-9._+%-]+@[a-z0-9.-]+[.][a-z]{2,}", value):
            raise ValueError("Invalid email")
        return value


class CodeRequest(MailAddress):
    purpose: Literal["register", "password"]
    username: str | None = Field(default=None, max_length=32)
    password: str | None = Field(default=None, min_length=12, max_length=256)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value):
        return value.strip().lower() if value else value


class PasswordUpdate(MailAddress):
    password: str = Field(min_length=12, max_length=256)
    code: str = Field(pattern=r"^[0-9]{6}$")


class ReporterProfile(Base):
    __tablename__ = "reporter_profiles"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(120), default="")
    district: Mapped[str] = mapped_column(String(100), default="")
    organization: Mapped[str] = mapped_column(String(160), default="")


class Session(Base):
    __tablename__ = "sessions"
    token_hash: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    expires: Mapped[int]


class Article(Base):
    __tablename__ = "articles"
    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: str(uuid4()))
    author_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str]
    summary: Mapped[str]
    body: Mapped[str] = mapped_column(Text)
    district: Mapped[str]
    ward: Mapped[str] = mapped_column(default="")
    category: Mapped[str]
    source: Mapped[str]
    event_time: Mapped[str]
    language: Mapped[str] = mapped_column(default="en")
    status: Mapped[str] = mapped_column(default="draft", index=True)
    scope: Mapped[str] = mapped_column(default="local")
    importance: Mapped[int] = mapped_column(default=1)
    published_at: Mapped[int] = mapped_column(default=0)
    audio_file: Mapped[str] = mapped_column(default="")
    is_demo: Mapped[bool] = mapped_column(default=False)
    place: Mapped["StoryPlace | None"] = relationship(lazy="selectin", cascade="all, delete-orphan", uselist=False)
    presentation: Mapped["ArticlePresentation | None"] = relationship(lazy="selectin", cascade="all, delete-orphan", uselist=False)


class StoryPlace(Base):
    """An optional public event location, independent from reporters' profiles."""
    __tablename__ = "story_places"
    article_id: Mapped[str] = mapped_column(ForeignKey("articles.id"), primary_key=True)
    municipality: Mapped[str] = mapped_column(default="")
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)


class ArticlePresentation(Base):
    """Optional presentation data in a new table, preserving existing article rows."""
    __tablename__ = "article_presentations"
    article_id: Mapped[str] = mapped_column(ForeignKey("articles.id"), primary_key=True)
    images: Mapped[list] = mapped_column(JSON, default=list)
    references: Mapped[list] = mapped_column(JSON, default=list)
    breaking_until: Mapped[int] = mapped_column(default=0, index=True)


class ArticleAudio(Base):
    __tablename__ = "article_audio"
    article_id: Mapped[str] = mapped_column(ForeignKey("articles.id"), primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary)
    mime: Mapped[str]


class StoryPhoto(Base):
    __tablename__ = "story_photos"
    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: str(uuid4()))
    article_id: Mapped[str] = mapped_column(ForeignKey("articles.id"), index=True)
    jpeg: Mapped[bytes] = mapped_column(LargeBinary)


class SavedPoster(Base):
    __tablename__ = "saved_posters"
    owner: Mapped[str] = mapped_column(primary_key=True)
    story: Mapped[str] = mapped_column(primary_key=True)
    layout: Mapped[str] = mapped_column(primary_key=True)
    settings: Mapped[dict] = mapped_column(JSON)
    updated: Mapped[int]
    image: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)


class PosterTextStyle(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start: int = Field(ge=0, le=200)
    end: int = Field(ge=1, le=200)
    color: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    highlight: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    bold: bool = False


class PosterSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    headline: str = Field(min_length=1, max_length=200)
    summary: str = Field(max_length=600)
    location: str = Field(max_length=120)
    date: str = Field(max_length=64)
    credit: str = Field(max_length=200)
    photo: int = Field(ge=-1, le=7)
    size: int = Field(ge=28, le=115)
    lift: int = Field(ge=0, le=780)
    zoom: int = Field(ge=100, le=220)
    x: int = Field(ge=0, le=100)
    y: int = Field(ge=0, le=100)
    watermark: int = Field(default=0, ge=0, le=100)  # Accepted for legacy posters only.
    styles: list[PosterTextStyle] = Field(default_factory=list, max_length=80)


class StoryOpens(Base):
    __tablename__ = "story_opens"
    day: Mapped[int] = mapped_column(primary_key=True)
    story: Mapped[str] = mapped_column(primary_key=True)
    opens: Mapped[int] = mapped_column(default=1)


class Review(Base):
    __tablename__ = "reviews"
    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: str(uuid4()))
    article_id: Mapped[str] = mapped_column(ForeignKey("articles.id"))
    actor_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    decision: Mapped[str]
    reason: Mapped[str]
    timestamp: Mapped[int] = mapped_column(default=lambda: int(time.time()))


class RoleAudit(Base):
    __tablename__ = "role_audits"
    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: str(uuid4()))
    actor_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    target_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    previous_role: Mapped[str]
    new_role: Mapped[str]
    timestamp: Mapped[int] = mapped_column(default=lambda: int(time.time()))


def password_hash(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    result = hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()
    return salt + ":" + result


class Login(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)


class RoleAssignment(BaseModel):
    role: Literal["reader", "admin", "contributor", "reporter", "editor", "senior_editor"]
    verified: bool
    active: bool
    display_name: str = Field(default="", max_length=120)
    district: str = Field(default="", max_length=100)
    organization: str = Field(default="", max_length=160)


class ImageInput(BaseModel):
    url: HttpUrl
    caption: str = Field(default="", max_length=500)
    alt: str = Field(default="News photograph", max_length=500)

    @field_validator("url")
    @classmethod
    def https_only(cls, value):
        if value.scheme != "https" or value.username or value.password:
            raise ValueError("Use an HTTPS URL without embedded credentials")
        return value


class ReferenceInput(ImageInput):
    title: str = Field(min_length=1, max_length=200)


class Place(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    municipality: str = Field(default="", max_length=100)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def check_pair(self):
        if (self.lat is None) != (self.lon is None):
            raise ValueError("Enter both event coordinates or leave both blank")
        return self


class StoryImage(BaseModel):
    url: str = Field(max_length=2000000)
    caption: str = Field(default="", max_length=500)
    alt: str = Field(default="News photograph", max_length=500)
    after: int | None = Field(default=None, ge=0, le=30000)

    @field_validator("url")
    @classmethod
    def photo_url(cls, value):
        if re.fullmatch(r"/story-images/[0-9a-f-]{36}", value) or value.startswith("data:image/jpeg;base64,"):
            return value
        return str(ImageInput(url=value).url)


def store_photos(s, article, draft):
    photos = []
    previous = set(s.scalars(select(StoryPhoto.id).where(StoryPhoto.article_id == article.id)))
    used = set()
    paragraphs = sum(bool(line.strip()) for line in draft.body.split("\n"))
    for i, image in enumerate(draft.images):
        pos = image.after if image.after is not None else (paragraphs if i else 0)
        if pos > paragraphs or (pos == 0 and any(row["after"] == 0 for row in photos)):
            raise HTTPException(422, "Choose one cover and valid paragraph positions")
        url = image.url
        if url.startswith("data:"):
            try:
                raw = base64.b64decode(url.split(",", 1)[1], validate=True)
                with Image.open(BytesIO(raw), formats=["JPEG"]) as im:
                    if max(im.size) > 2400:
                        raise ValueError()
                    buffer = BytesIO()
                    ImageOps.exif_transpose(im).convert("RGB").save(buffer, format="JPEG", quality=85)
            except Exception as exc:
                raise HTTPException(422, "Invalid story photo") from exc
            photo = StoryPhoto(id=str(uuid4()), article_id=article.id, jpeg=buffer.getvalue())
            s.add(photo)
            url = "/story-images/" + photo.id
        elif url.startswith("/"):
            key = url.split("/")[-1]
            if key not in previous:
                raise HTTPException(422, "Photo does not belong to this draft")
            used.add(key)
        photos.append(dict(url=url, after=pos, caption=image.caption, alt=image.alt))
    if previous - used:
        s.execute(delete(StoryPhoto).where(StoryPhoto.id.in_(previous - used)))
    return sorted(photos, key=lambda row: row["after"])


class Draft(BaseModel):
    place: Place | None = None
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    title: str = Field(min_length=5, max_length=200)
    summary: str = Field(min_length=10, max_length=600)
    body: str = Field(min_length=20, max_length=30000)
    district: str = Field(default="", max_length=100)
    ward: str = Field(default="", max_length=20)
    category: str = Field(min_length=2, max_length=60)
    source: str = Field(min_length=5, max_length=2000)
    event_time: str = Field(default="", max_length=100)
    scope: Literal["local", "national", "international"] = "local"
    language: Literal["en", "ne"] = "en"
    images: list[StoryImage] = Field(default_factory=list, max_length=8)
    references: list[ReferenceInput] = Field(default_factory=list, max_length=12)

    @model_validator(mode="after")
    def area(self):
        # Ignore client-supplied address fields. A private draft can wait for GPS.
        self.ward = self.district = ""
        if self.scope == "local" and self.place and self.place.lat is not None:
            area = locate(self.place.lat, self.place.lon)
            self.district = area["district"]
            self.place = Place(**{k: area[k] for k in ("lat", "lon", "municipality")})
        else:
            self.place = None
        return self


class Decision(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    action: Literal["publish", "return", "reject"]
    reason: str = Field(min_length=5, max_length=2000)
    scope: Literal["local", "national", "international"] = "local"
    importance: int = Field(default=1, ge=1, le=5)
    breaking_hours: int = Field(default=0, ge=0, le=24)


class Search(BaseModel):
    query: str = Field(min_length=1, max_length=300)


def article_json(a):
    fields = ("id", "title", "summary", "body", "district", "ward", "category", "source",
              "event_time", "language", "status", "scope", "importance", "published_at", "is_demo")
    presentation = a.presentation
    return {**{key: getattr(a, key) for key in fields},
            "place": Place.model_validate(a.place, from_attributes=True).model_dump() if a.place else None,
            "images": presentation.images if presentation else [],
            "references": presentation.references if presentation else [],
            "is_breaking": bool(presentation and presentation.breaking_until > time.time()),
            "breaking_until": presentation.breaking_until if presentation else 0,
            "audio_url": f"/articles/{a.id}/audio" if a.audio_file and a.status == "published" else None}


class NoticeState(Base):
    __tablename__ = "notice_monitor"
    key: Mapped[str] = mapped_column(primary_key=True)
    data: Mapped[dict] = mapped_column(JSON)


class OfficeLink(Base):
    __tablename__ = "office_links"
    url: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    nepali: Mapped[str]
    level: Mapped[str]
    province: Mapped[str]
    district: Mapped[str] = mapped_column(index=True)
    kind: Mapped[int]


class Bulletin(Base):
    __tablename__ = "bulletins"
    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: str(uuid4()))
    author: Mapped[str]
    reviewer: Mapped[str | None]
    status: Mapped[str] = mapped_column(default="pending")
    source_key: Mapped[str | None] = mapped_column(unique=True)
    data: Mapped[dict] = mapped_column(JSON)


# Increment the relevant version whenever the terms change.
AGREEMENT_VERSIONS = {"notice": "notice-1.0"}
AGREEMENTS = {
    "role": {
        "en": [
            "Role application agreement",
            "I confirm the details and citizenship document I provided are mine and accurate. I allow the Super Admin to review them to verify my identity and assess this request.",
            "If approved, I will check my sources, respect privacy and copyright, disclose conflicts of interest and use only the permissions granted to me.",
            "Arko Update keeps a record of my acceptance. The application documents are removed from the review system after a decision."
        ],
        "ne": [
            "भूमिका आवेदन सम्झौता",
            "मैले दिएको विवरण र नागरिकताको प्रतिलिपि मेरै र सही हुन्। मेरो पहिचान र आवेदन जाँच्न सुपर एडमिनले यी कागजात हेर्न सक्नुहुन्छ।",
            "स्वीकृति पाएमा म स्रोत जाँच्नेछु, गोपनीयता र प्रतिलिपि अधिकारको सम्मान गर्नेछु, स्वार्थ बाझिएमा जानकारी दिनेछु र दिइएका अधिकार मात्र प्रयोग गर्नेछु।",
            "अर्को अपडेटले मेरो सहमतिको अभिलेख राख्छ। निर्णयपछि आवेदनका कागजात समीक्षा प्रणालीबाट हटाइन्छन्।"
        ]
    },
    "notice": {
        "en": [
            "Notice submission agreement",
            "I have checked this notice for accuracy and have permission to share its text and any attachment.",
            "I have removed private information that should not be made public. I understand that anyone can download an approved attachment.",
            "I allow Arko Update to review this submission, publish it if approved and keep a record of my acceptance."
        ],
        "ne": [
            "सूचना प्रकाशन सम्झौता",
            "मैले सूचनाको विवरण जाँचेको छु। यसको पाठ र संलग्न फाइल साझा गर्ने अनुमति मसँग छ।",
            "सार्वजनिक गर्न नहुने व्यक्तिगत विवरण हटाएको छु। स्वीकृत फाइल जोसुकैले डाउनलोड गर्न सक्छ भन्ने बुझेको छु।",
            "अर्को अपडेटलाई यो सूचना समीक्षा गर्न, स्वीकृत भए सार्वजनिक गर्न र मेरो सहमतिको अभिलेख राख्न अनुमति दिन्छु।"
        ]
    }
}


class AgreementAcceptance(Base):
    __tablename__ = "agreement_acceptances"
    submission_id: Mapped[str] = mapped_column(primary_key=True)
    account_id: Mapped[str]
    receipt: Mapped[dict] = mapped_column(JSON)


RoleName = Literal["contributor", "reporter", "editor", "senior_editor"]


class RoleTerms(Base):
    __tablename__ = "role_terms"
    role: Mapped[str] = mapped_column(primary_key=True)
    revision: Mapped[int] = mapped_column(primary_key=True)
    en: Mapped[str] = mapped_column(Text)
    ne: Mapped[str] = mapped_column(Text)
    edited_by: Mapped[str]
    updated: Mapped[int]


class TermsUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    version: str
    en: str = Field(min_length=10, max_length=6000)
    ne: str = Field(min_length=10, max_length=6000)


def current_terms(s, role):
    latest = s.scalar(select(RoleTerms).where(RoleTerms.role == role).order_by(RoleTerms.revision.desc()).limit(1))
    revision = latest.revision if latest else 1
    return dict(role=role, version=f"{role}-{revision}", revision=revision,
                en=latest.en if latest else "\n\n".join(AGREEMENTS["role"]["en"][1:]),
                ne=latest.ne if latest else "\n\n".join(AGREEMENTS["role"]["ne"][1:]))


def agreement_text(kind, language, s=None, role=None):
    if kind == "role":
        if not role:
            raise HTTPException(422, "Choose a role")
        terms = current_terms(s, role)
        return dict(kind=kind, language=language, role=role, version=terms["version"],
                    text=[AGREEMENTS[kind][language][0], *terms[language].split("\n\n")])
    return dict(kind=kind, language=language, version=AGREEMENT_VERSIONS[kind],
                text=AGREEMENTS[kind][language])


def accepted_terms(accepted: Literal["yes"] = Form(...), terms_language: Literal["en", "ne"] = Form(...),
                   terms_version: str = Form(...)):
    return terms_language, terms_version


def accept_current(kind, answer, s=None, role=None):
    language, version = answer
    terms = agreement_text(kind, language, s, role)
    if version != terms["version"]:
        raise HTTPException(412, "Agreement updated. Read and accept the current version.")
    return dict(terms, accepted_at=int(time.time()))


def notice_acceptance(answer=Depends(accepted_terms)):
    return accept_current("notice", answer)


class NoticeAttachment(Base):
    __tablename__ = "notice_attachments"
    bulletin_id: Mapped[str] = mapped_column(ForeignKey("bulletins.id"), primary_key=True)
    mime: Mapped[str]
    content: Mapped[bytes] = mapped_column(LargeBinary)


def create_app(database_url=None, media_dir=None):
    Path(".data").mkdir(exist_ok=True)
    # Keep an upgraded laptop database isolated from pre-upgrade local servers.
    default_db = "news-verified.db" if Path(".data/news-verified.db").is_file() else "news.db"
    url = database_url or os.getenv("NEWS_DATABASE_URL", "sqlite:///.data/" + default_db)
    engine = create_engine(url, pool_pre_ping=True, connect_args={"check_same_thread": False} if url.startswith("sqlite") else {})
    Base.metadata.create_all(engine)  # Development schema only; production needs migrations.
    sessions = sessionmaker(engine, expire_on_commit=False)
    with sessions() as session:
        sync_names(session)
        session.commit()
    media = Path(media_dir or os.getenv("NEWS_MEDIA_DIR", ".data/media"))
    media.mkdir(parents=True, exist_ok=True)
    private_folder = media.resolve().parent / "private-accounts"
    from .notice_watch import lifespan
    app = FastAPI(lifespan=lifespan, title="Arko Update", version="0.4.0")
    app.state.sessions = sessions

    def db():
        with sessions() as s:
            yield s

    def identity(authorization: str = Header(default=""), s=Depends(db)):
        if not authorization.startswith("Bearer "):
            raise HTTPException(401, "Sign in required")
        token = hashlib.sha256(authorization[7:].encode()).hexdigest()
        session = s.get(Session, token)
        user = s.get(User, session.user_id) if session and session.expires > time.time() else None
        if not user or not user.active:
            raise HTTPException(401, "Session expired or account inactive")
        return user

    def contributor(u=Depends(identity), s=Depends(db)):
        if not u.verified or u.role not in ("contributor", "reporter", "editor", "senior_editor"):
            raise HTTPException(403, "Verified contributor access required")
        if u.role in ("contributor", "reporter"):
            profile = s.get(ReporterProfile, u.id)
            if not profile or not profile.display_name.strip():
                raise HTTPException(403, "Complete and verify the reporter profile before posting")
        return u

    def editor(u=Depends(contributor)):
        if u.role not in ("editor", "senior_editor"):
            raise HTTPException(403, "Editor access required")
        return u

    def super_admin(u=Depends(identity)):
        if not u.verified or u.role != "super_admin":
            raise HTTPException(403, "Super Admin access required")
        return u

    def own_draft(s, article_id, u):
        a = s.get(Article, article_id, with_for_update=True)
        if not a or a.author_id != u.id:
            raise HTTPException(404, "Draft not found")
        if a.status not in ("draft", "returned"):
            raise HTTPException(409, "Only draft or returned articles can be changed")
        return a

    @app.get("/health")
    def health():
        return {"status": "ok", "app": "Arko Update"}

    def manager(u=Depends(identity)):
        if not u.verified or u.role not in ("super_admin", "admin"):
            raise HTTPException(403, "Account management required")
        return u

    def signup_options(s):
        opts = s.get(SignupOptions, 1)
        return {"readers": opts.readers, "applications": opts.applications} if opts else {
            "readers": True, "applications": True}

    @app.get("/admin/settings")
    def get_options(u=Depends(super_admin), s=Depends(db)):
        return signup_options(s)

    @app.put("/admin/settings")
    def save_options(data: SignupInput, u=Depends(super_admin), s=Depends(db)):
        s.merge(SignupOptions(id=1, **data.model_dump()))
        s.commit()
        return signup_options(s)

    reader_cookie = "arko_reader"
    reader_path = "/reader-auth"
    reader_ttl = 8 * 3600

    def reader_guard(request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        if request.headers.get("X-Arko-Reader") != "1":
            raise HTTPException(403, "Use the reader app")
        return hashlib.sha256(request.cookies.get(reader_cookie, "").encode()).hexdigest()

    def username_for(s, email):
        entry = s.get(AccountName, email)
        return entry.username if entry else email.split("@")[0]

    def resolve_email(s, value):
        value = value.strip().lower()
        if "@" in value:
            return value
        entry = s.scalar(select(AccountName.email).where(AccountName.username == value))
        if entry:
            return entry
        # Support staff added by the local bootstrap after startup.
        sync_names(s)
        return s.scalar(select(AccountName.email).where(AccountName.username == value))

    # Single-server verification. Restarting without a configured key expires pending codes.
    otp_secret = os.environ.get("ARKO_OTP_SECRET", "").encode() or secrets.token_bytes(32)
    otp_lock = Lock()
    sends = deque()

    def fingerprint(data, purpose, code):
        values = [data.email, purpose, code]
        if purpose == "register":
            values.extend([data.username, data.password])
        body = json.dumps(values).encode()
        return hmac.new(otp_secret, body, hashlib.sha256).hexdigest()

    def check_available(s, data):
        sync_names(s)
        if s.scalar(select(AccountName.email).where(or_(
                AccountName.mailbox == mailbox_key(data.email), AccountName.username == data.username))):
            raise HTTPException(409, "Username or Gmail unavailable")

    def password_owner(s, email):
        return (s.scalar(select(User).where(User.email == email)) or
                s.scalar(select(ReaderAccount).where(ReaderAccount.email == email)))

    @app.post("/reader-auth/otp")
    def request_code(data: CodeRequest, guard=Depends(reader_guard), s=Depends(db)):
        now = int(time.time())
        if data.purpose == "register":
            if not signup_options(s)["readers"]:
                raise HTTPException(403, "Registration closed")
            if not data.password or not data.username or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,31}",data.username):
                raise HTTPException(422, "Invalid username")
            if not re.fullmatch(r"[a-z0-9]+(?:[.][a-z0-9]+)*@gmail[.]com",data.email):
                raise HTTPException(422, "Use a Gmail address")
            check_available(s, data)
        elif data.username is not None or data.password is not None:
            raise HTTPException(422, "Only email is required")
        if not email_codes.settings():
            raise HTTPException(503, "Email delivery is not configured")
        key = data.purpose + ":" + mailbox_key(data.email)
        with otp_lock:
            while sends and sends[0] <= now - 3600:
                sends.popleft()
            item = s.get(EmailCode, key)
            if len(sends) >= 100 or (item and now - item.sent < 60):
                raise HTTPException(429, "Try later")
            if not item:
                item = EmailCode(key=key, window=now, count=0)
                s.add(item)
            if now - item.window >= 3600:
                item.window, item.count = now, 0
            if item.count >= 5:
                raise HTTPException(429, "Try later")
            sends.append(now)
            item.count += 1
            item.sent, item.tries = now, 0
            code = f"{secrets.randbelow(1_000_000):06d}"
            item.digest = digest = fingerprint(data, data.purpose, code)
            s.execute(delete(EmailCode).where(EmailCode.sent < now - 86400))
            s.commit()
        # Use the same response for unknown addresses on the recovery form.
        if data.purpose == "register" or password_owner(s, data.email):
            try:
                email_codes.send(data.email, data.purpose, code)
            except Exception:
                s.execute(sql_update(EmailCode).where(EmailCode.key == key, EmailCode.digest == digest)
                          .values(digest="", sent=0))
                s.commit()
                raise HTTPException(503, "Email could not be delivered") from None
        return {"status": "requested", "resend_after": 60}

    def verify_code(s, data, purpose):
        key = purpose + ":" + mailbox_key(data.email)
        active = (EmailCode.key == key, EmailCode.tries < 5,
                  EmailCode.digest != "", EmailCode.sent > int(time.time()) - 600)
        digest = fingerprint(data, purpose, data.code)
        # Consume and update the password in one transaction, including concurrent requests.
        if s.execute(sql_update(EmailCode).where(*active, EmailCode.digest == digest)
                     .values(digest="")).rowcount != 1:
            s.execute(sql_update(EmailCode).where(*active).values(tries=EmailCode.tries + 1))
            s.commit()
            raise HTTPException(400, "Invalid or expired verification code")

    @app.post("/reader-auth/password")
    def set_password(data: PasswordUpdate, response: Response, guard=Depends(reader_guard), s=Depends(db)):
        verify_code(s, data, "password")
        account = password_owner(s, data.email)
        if not account:
            raise HTTPException(400, "Invalid or expired verification code")
        account.password = password_hash(data.password)
        s.execute(delete(ReaderSession).where(ReaderSession.reader_id == account.id))
        s.execute(delete(Session).where(Session.user_id == account.id))
        s.commit()
        response.delete_cookie(reader_cookie, path=reader_path)
        response.delete_cookie("arko_transfer", path="/auth/claim")
        return {"status": "changed"}



    def create_reader(s, data: ReaderCredentials):
        check_available(s, data)
        verify_code(s, data, "register")
        password = password_hash(data.password)
        account = ReaderAccount(email=data.email, password=password)
        s.add(account)
        s.add(AccountName(email=data.email, username=data.username, mailbox=mailbox_key(data.email)))
        try:
            s.flush()
        except IntegrityError:
            s.rollback()
            raise HTTPException(409, "Username or Gmail already registered")
        return account

    def reader_view(account, s):
        if not account:
            return {"email": None}
        return {"email": account.email, "username": username_for(s, account.email),
                "application": request_view(own_request(s, account))}

    def start_reader(account, request, response, previous, s):
        token = secrets.token_urlsafe(32)
        now = int(time.time())
        s.execute(delete(ReaderSession).where(or_(ReaderSession.expires <= now,
                                                  ReaderSession.digest == previous)))
        s.add(ReaderSession(digest=hashlib.sha256(token.encode()).hexdigest(),
                            reader_id=account.id, expires=now + reader_ttl))
        s.commit()
        response.set_cookie(reader_cookie, token, max_age=reader_ttl, path=reader_path,
                            secure=request.url.scheme == "https", httponly=True, samesite="strict")
        return reader_view(account, s)

    @app.post("/reader-auth/register", status_code=201)
    def reader_signup(data: ReaderCredentials, request: Request, response: Response,
                      previous=Depends(reader_guard), s=Depends(db)):
        if not signup_options(s)["readers"]:
            raise HTTPException(403, "Reader registration is closed")
        account = create_reader(s, data)
        return start_reader(account, request, response, previous, s)

    def staff_handoff(staff, request, response, previous, s):
        # A short-lived single-use handoff keeps credentials out of URLs and JS storage.
        code = secrets.token_urlsafe(32)
        s.execute(delete(ReaderSession).where(ReaderSession.digest == previous))
        s.execute(delete(Session).where(Session.expires <= int(time.time())))
        s.add(Session(token_hash="web:" + hashlib.sha256(code.encode()).hexdigest(),
                      user_id=staff.id, expires=int(time.time()) + 60))
        s.commit()
        response.delete_cookie(reader_cookie, path=reader_path)
        response.set_cookie("arko_transfer", code, max_age=60, path="/auth/claim",
                            secure=request.url.scheme == "https", httponly=True, samesite="strict")
        return {"control": True}

    google_path = "/reader-auth/google"
    google_cookie = "arko_google_challenge"

    def require_google():
        audience = google_signin.client_id()
        if not audience:
            raise HTTPException(503, "Google sign-in is not configured")
        return audience

    @app.post(google_path + "/start")
    def google_start(request: Request, response: Response, guard=Depends(reader_guard), s=Depends(db)):
        audience = require_google()
        key = secrets.token_urlsafe(32)
        now = int(time.time())
        nonce = secrets.token_urlsafe(32)
        previous = hashlib.sha256(request.cookies.get(google_cookie, "").encode()).hexdigest()
        s.execute(delete(GoogleAttempt).where(or_(GoogleAttempt.expires <= now,
                                                 GoogleAttempt.digest == previous)))
        s.add(GoogleAttempt(digest=hashlib.sha256(key.encode()).hexdigest(),
                            nonce=nonce, expires=now + 300, audience=audience))
        s.commit()
        response.set_cookie(google_cookie, key, max_age=300, path=google_path,
                            secure=request.url.scheme == "https", httponly=True, samesite="strict")
        return {"client_id": audience, "nonce": nonce}

    def attempt_for(request, s):
        digest = hashlib.sha256(request.cookies.get(google_cookie, "").encode()).hexdigest()
        attempt = s.get(GoogleAttempt, digest)
        if not attempt or attempt.expires <= time.time() or attempt.audience != require_google():
            raise HTTPException(401, "Restart Google sign-in")
        return attempt

    def google_session(s, account, request, response, previous, attempt):
        result = s.execute(delete(GoogleAttempt).where(GoogleAttempt.digest == attempt.digest,
                                                        GoogleAttempt.expires > time.time()))
        if result.rowcount != 1:
            raise HTTPException(401, "Restart Google sign-in")
        response.delete_cookie(google_cookie, path=google_path)
        if isinstance(account, User):
            check_access(account, s)
            return staff_handoff(account, request, response, previous, s)
        if s.get(ReaderBlock, account.id):
            raise HTTPException(403, "Account inactive")
        return start_reader(account, request, response, previous, s)

    @app.post(google_path + "/verify")
    def google_verify(data: GoogleCredential, request: Request, response: Response,
                      previous=Depends(reader_guard), s=Depends(db)):
        attempt = attempt_for(request, s)
        if attempt.subject:
            raise HTTPException(401, "Restart Google sign-in")
        sub, email = google_signin.verified(data.credential, attempt.nonce, attempt.audience)
        link = s.get(GoogleLink, sub)
        if link:
            account = s.get(User, link.account_id) or s.get(ReaderAccount, link.account_id)
            if not account or mailbox_key(account.email) != mailbox_key(email):
                raise HTTPException(403, "Linked address changed")
            return google_session(s, account, request, response, previous, attempt)
        entry = s.scalar(select(AccountName).where(AccountName.mailbox == mailbox_key(email)))
        account = password_owner(s, entry.email if entry else email)
        if not account and not signup_options(s)["readers"]:
            raise HTTPException(403, "Registration closed")
        if account and s.scalar(select(GoogleLink.subject).where(GoogleLink.account_id == account.id)):
            raise HTTPException(409, "Already linked")
        updated = s.execute(sql_update(GoogleAttempt).where(GoogleAttempt.digest == attempt.digest,
            GoogleAttempt.subject.is_(None), GoogleAttempt.expires > time.time()).values(
                subject=sub, email=email, target=account.id if account else None))
        if updated.rowcount != 1:
            raise HTTPException(401, "Restart Google sign-in")
        s.commit()
        return {"next": "link" if account else "username", "email": email}

    @app.post(google_path + "/finish")
    def google_finish(data: GoogleFinish, request: Request, response: Response,
                      previous=Depends(reader_guard), s=Depends(db)):
        attempt = attempt_for(request, s)
        if not attempt.subject:
            raise HTTPException(401, "Verify Google first")
        try:
            if attempt.target:
                account = s.get(User, attempt.target) or s.get(ReaderAccount, attempt.target)
                if not account or mailbox_key(account.email) != mailbox_key(attempt.email):
                    raise HTTPException(403, "Account changed")
                if not data.password or data.username:
                    raise HTTPException(422, "Confirm Arko password")
                if not hmac.compare_digest(password_hash(data.password, account.password.split(":")[0]), account.password):
                    s.delete(attempt)
                    s.commit()
                    raise HTTPException(401, "Wrong password. Restart Google sign-in")
            else:
                if not signup_options(s)["readers"]:
                    raise HTTPException(403, "Registration closed")
                if data.password or not data.username:
                    raise HTTPException(422, "Choose a username")
                try:
                    address = ReaderAddress(email=attempt.email, username=data.username)
                except ValueError:
                    raise HTTPException(422, "Invalid username") from None
                check_available(s, address)
                account = ReaderAccount(email=address.email, password="google-only:")
                s.add(account)
                s.add(AccountName(email=address.email, username=address.username, mailbox=mailbox_key(address.email)))
                s.flush()
            s.add(GoogleLink(subject=attempt.subject, account_id=account.id))
            return google_session(s, account, request, response, previous, attempt)
        except IntegrityError:
            s.rollback()
            raise HTTPException(409, "Username or account already linked") from None



    @app.post("/reader-auth/login")
    def reader_login(data: WebLogin, request: Request, response: Response,
                     previous=Depends(reader_guard), s=Depends(db)):
        email = resolve_email(s, data.email)
        staff = s.scalar(select(User).where(User.email == email))
        if staff:
            check_staff(staff, data.password, s)
            return staff_handoff(staff, request, response, previous, s)
        account = s.scalar(select(ReaderAccount).where(ReaderAccount.email == email))
        stored = account.password if account else "0" * 32 + ":" + "0" * 128
        candidate = password_hash(data.password, stored.split(":")[0])
        if not hmac.compare_digest(candidate, stored) or not account or s.get(ReaderBlock, account.id):
            raise HTTPException(401, "Invalid credentials")
        return start_reader(account, request, response, previous, s)

    @app.get("/reader-auth/me")
    def reader_me(digest=Depends(reader_guard), s=Depends(db)):
        session = s.get(ReaderSession, digest)
        account = s.get(ReaderAccount, session.reader_id) if session and session.expires > time.time() else None
        if account:
            return reader_view(account, s)
        user = web_staff(s, digest)
        if not user:
            return {"email": None}
        return {"email": user.email, "username": username_for(s, user.email), "role": user.role}

    def web_staff(s, digest):
        session = s.get(Session, digest)
        user = s.get(User, session.user_id) if session and session.expires > time.time() else None
        return user if user and user.active and user.verified else None

    @app.post("/reader-auth/control")
    def resume_control(request: Request, digest=Depends(reader_guard), s=Depends(db)):
        user = web_staff(s, digest)
        if not user:
            raise HTTPException(401, "Staff sign-in required")
        check_access(user, s)
        return {"token": request.cookies[reader_cookie], "username": username_for(s, user.email),
                "email": user.email, "role": user.role, "verified": True}

    @app.post("/reader-auth/logout")
    def reader_logout(response: Response, digest=Depends(reader_guard), s=Depends(db)):
        s.execute(delete(ReaderSession).where(ReaderSession.digest == digest))
        s.execute(delete(Session).where(Session.token_hash == digest))
        s.commit()
        response.delete_cookie(reader_cookie, path=reader_path)
        return {"email": None}

    @app.post("/auth/claim")
    def claim(request: Request, response: Response, guard=Depends(reader_guard), s=Depends(db)):
        digest = "web:" + hashlib.sha256(request.cookies.get("arko_transfer", "").encode()).hexdigest()
        uid = s.scalar(select(Session.user_id).where(Session.token_hash == digest,
                                                     Session.expires > time.time()))
        if not uid or s.execute(delete(Session).where(Session.token_hash == digest)).rowcount != 1:
            raise HTTPException(401, "Sign in again")
        user = s.get(User, uid)
        if not user or not user.active or not user.verified:
            raise HTTPException(403, "Access unavailable")
        response.delete_cookie("arko_transfer", path="/auth/claim")
        result = staff_session(user, s)
        response.set_cookie(reader_cookie, result["token"], path=reader_path, httponly=True,
                            secure=request.url.scheme == "https", samesite="strict")
        return result

    @app.post("/auth/login")
    def login(data: Login, s=Depends(db)):
        u = s.scalar(select(User).where(User.email == resolve_email(s, data.email)))
        check_staff(u, data.password, s)
        return staff_session(u, s)

    def check_staff(u, password, s):
        stored = u.password if u else password_hash("invalid", "0" * 32)
        if not hmac.compare_digest(password_hash(password, stored.split(":")[0]), stored) or not u or not u.active:
            raise HTTPException(401, "Invalid credentials")
        check_access(u, s)

    def check_access(u, s):
        if not u.active:
            raise HTTPException(403, "Account inactive")
        if not u.verified:
            raise HTTPException(403, "Your reporter account is awaiting newsroom verification")
        if u.role in ("contributor", "reporter"):
            profile = s.get(ReporterProfile, u.id)
            if not profile or not profile.display_name.strip():
                raise HTTPException(403, "Your reporter profile is awaiting newsroom review")
    
    def staff_session(u, s):
        token = secrets.token_urlsafe(32)
        s.add(Session(token_hash=hashlib.sha256(token.encode()).hexdigest(), user_id=u.id,
                      expires=int(time.time()) + 28800))
        s.commit()
        return {"token": token, "username": username_for(s, u.email), "role": u.role, "verified": u.verified, "email": u.email}

    @app.post("/auth/register")
    def register_reporter():
        raise HTTPException(422, "Register as a reader, then apply in the Control Room")

    @app.post("/auth/logout")
    def logout(authorization: str = Header(default=""), u=Depends(identity), s=Depends(db)):
        record = s.get(Session, hashlib.sha256(authorization[7:].encode()).hexdigest())
        s.delete(record)
        s.commit()
        return {"status": "signed_out"}

    @app.get("/admin/users")
    def users(u=Depends(manager), s=Depends(db)):
        profiles = {profile.user_id: profile for profile in s.scalars(select(ReporterProfile))}
        rows = [{"id": user.id, "email": user.email, "role": user.role,
                 "verified": user.verified, "active": user.active,
                 "display_name": profiles[user.id].display_name if user.id in profiles else "",
                 "district": profiles[user.id].district if user.id in profiles else "",
                 "organization": profiles[user.id].organization if user.id in profiles else ""}
                for user in s.scalars(select(User).order_by(User.email))]

        if u.role == "super_admin":
            blocked = set(s.scalars(select(ReaderBlock.reader_id)))
            rows.extend({"id": "reader-" + r.id, "email": r.email, "role": "reader",
                         "verified": False, "active": r.id not in blocked,
                         "display_name": "", "district": "", "organization": ""}
                        for r in s.scalars(select(ReaderAccount).order_by(ReaderAccount.email)))
        names = dict(s.execute(select(AccountName.email, AccountName.username)).all())
        for row in rows:
            row["username"] = names.get(row["email"], row["email"].split("@")[0])
        return rows

    def reader_identity(digest=Depends(reader_guard), s=Depends(db)):
        session = s.get(ReaderSession, digest)
        account = s.get(ReaderAccount, session.reader_id) if session and session.expires > time.time() else None
        if not account or s.get(ReaderBlock, account.id):
            raise HTTPException(401, "Sign in again")
        return account

    def request_view(row):
        if not row:
            return None
        return {key: getattr(row, key) for key in (
            "id", "current_role", "role", "display_name", "district", "organization",
            "experience", "created", "status", "note")}

    def own_request(s, account):
        return s.scalar(select(AccessRequest).where(AccessRequest.email == account.email,
                                                    AccessRequest.account_id == account.id))

    @app.get("/auth/application")
    def staff_application(account=Depends(identity), s=Depends(db)):
        return request_view(own_request(s, account))

    @app.get("/agreements/{kind}/{language}")
    def agreement(kind: Literal["role", "notice"], language: Literal["en", "ne"],
                  role: RoleName | None = None, s=Depends(db)):
        return agreement_text(kind, language, s, role)

    @app.get("/admin/role-agreements")
    def list_agreements(u=Depends(manager), s=Depends(db)):
        return [current_terms(s, role) for role in ("contributor","reporter","editor","senior_editor")]

    @app.put("/admin/role-agreements/{role}")
    def change_terms(role: RoleName, data: TermsUpdate, u=Depends(manager), s=Depends(db)):
        current = current_terms(s, role)
        if current["version"] != data.version:
            raise HTTPException(409, "A newer version exists. Copy your edits and refresh.")
        if current["en"] == data.en and current["ne"] == data.ne:
            return current
        s.add(RoleTerms(role=role, revision=current["revision"]+1, en=data.en, ne=data.ne,
                        updated=int(time.time()), edited_by=u.id))
        try:
            s.commit()
        except IntegrityError:
            s.rollback()
            raise HTTPException(409, "A newer version exists. Copy your edits and refresh.")
        return current_terms(s, role)

    def role_submission(role: RoleName = Form(...), address: str = Form(...), purpose: str = Form(...),
                        photo: UploadFile = File(...), answer=Depends(accepted_terms), s=Depends(db)):
        receipt = accept_current("role", answer, s, role)
        return role, seal(private_folder, address, photo, purpose, receipt), receipt

    def submit_application(s, account, submission):
        role, evidence, receipt = submission
        if not signup_options(s)["applications"]:
            raise HTTPException(403, "Applications closed")
        current = getattr(account, "role", "reader")
        if current in (role, "super_admin"):
            raise HTTPException(422, "Choose a different role")
        old = own_request(s, account)
        if old:
            if old.status == "pending":
                raise HTTPException(409, "Already awaiting review")
            s.delete(old)
            s.flush()
        profile = s.get(ReporterProfile, account.id)
        name = profile.display_name if profile and profile.display_name else username_for(s, account.email)
        # Never copy private address or citizenship into author metadata.
        row = AccessRequest(id=str(uuid4()), email=account.email, account_id=account.id, current_role=current,
                            role=role, display_name=name, organization="", district="", experience="")
        s.add(row)
        s.add(EditorEvidence(request_id=row.id, **evidence))
        s.add(AgreementAcceptance(submission_id=row.id, account_id=account.id, receipt=receipt))
        try:
            s.commit()
        except IntegrityError:
            s.rollback()
            raise HTTPException(409, "Application already exists")
        return request_view(row)

    @app.post("/reader-auth/apply", status_code=201)
    @app.post("/reader-auth/editor-application", status_code=201)
    def reader_apply(account=Depends(reader_identity), submission=Depends(role_submission), s=Depends(db)):
        return submit_application(s, account, submission)

    @app.post("/auth/application", status_code=201)
    @app.post("/auth/editor-application", status_code=201)
    def staff_apply(account=Depends(identity), submission=Depends(role_submission), s=Depends(db)):
        return submit_application(s, account, submission)

    @app.get("/admin/applications/{request_id}/evidence/{part}")
    def read_evidence(request_id: str, part: Literal["details", "photo", "agreement"],
                      u=Depends(super_admin), s=Depends(db)):
        row = s.get(AccessRequest, request_id)
        data = s.get(EditorEvidence, request_id)
        if not row or row.status != "pending" or not data or not getattr(data, part):
            raise HTTPException(404, "Document unavailable")
        cipher = vault(private_folder)
        info = cipher.decrypt(data.details)
        headers = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
                   "Content-Security-Policy": "default-src 'none'; sandbox"}
        if part == "details":
            return Response(info, media_type="application/json", headers=headers)
        mime = json.loads(info)[part + "_type"]
        ext = {"application/json": "json", "application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png"}[mime]
        headers["Content-Disposition"] = f'attachment; filename="{part}.{ext}"'
        return Response(cipher.decrypt(getattr(data, part)), media_type=mime, headers=headers)

    @app.get("/admin/applications")
    def applications(u=Depends(super_admin), s=Depends(db)):
        rows = s.scalars(select(AccessRequest).where(AccessRequest.status == "pending")
                         .order_by(AccessRequest.created))
        complete = set(s.scalars(select(EditorEvidence.request_id).where(
            EditorEvidence.photo.is_not(None), EditorEvidence.agreement.is_not(None))))
        return [dict(request_view(row), email=row.email, username=username_for(s, row.email),
                     documents=row.id in complete) for row in rows]

    @app.post("/admin/applications/{request_id}")
    def decide_access(request_id: str, data: ReviewAccess, u=Depends(super_admin), s=Depends(db)):
        row = s.get(AccessRequest, request_id)
        if not row or row.status != "pending":
            raise HTTPException(409, "Not pending")
        if row.email == u.email or row.current_role == "super_admin":
            raise HTTPException(403, "Protected account")
        evidence = s.get(EditorEvidence, row.id)
        if data.decision == "approved" and (not evidence or not evidence.photo or not evidence.agreement):
            raise HTTPException(409, "Citizenship document and agreement required")
        if data.decision == "approved" and not data.checked:
            raise HTTPException(422, "Confirm identity first")
        if data.decision == "rejected" and not data.note:
            raise HTTPException(422, "Enter a reason")
        changed = s.execute(sql_update(AccessRequest).where(
            AccessRequest.id == request_id, AccessRequest.status == "pending").values(
                status=data.decision, reviewer=u.id, note=data.note))
        if changed.rowcount != 1:
            raise HTTPException(409, "Already reviewed")
        if data.decision == "approved":
            if row.current_role == "reader":
                reader = s.get(ReaderAccount, row.account_id)
                if (not reader or reader.email != row.email or s.get(ReaderBlock, reader.id)
                        or s.scalar(select(User.id).where(User.email == row.email))):
                    raise HTTPException(409, "Reader is unavailable")
                s.execute(delete(ReaderSession).where(ReaderSession.reader_id == reader.id))
                target = User(id=reader.id, email=reader.email, password=reader.password,
                              role=row.role, active=True, verified=True)
                s.add(target)
                s.delete(reader)
                s.flush()
            else:
                target = s.get(User, row.account_id)
                if (not target or target.email != row.email or target.role != row.current_role
                        or not target.active or not target.verified):
                    raise HTTPException(409, "Staff account changed or inactive")
                s.execute(delete(Session).where(Session.user_id == target.id))
                target.role = row.role
            if not evidence or not s.get(ReporterProfile, target.id):
                s.merge(ReporterProfile(user_id=target.id, display_name=row.display_name,
                                        district=row.district, organization=row.organization))
            s.add(RoleAudit(actor_id=u.id, target_id=target.id,
                            previous_role=row.current_role, new_role=row.role))
        if evidence:
            s.delete(evidence)
        s.commit()
        return {"status": data.decision}

    @app.post("/admin/users", status_code=201)
    def create_managed_user(data: ReaderCredentials, u=Depends(super_admin), s=Depends(db)):
        if not signup_options(s)["readers"]:
            raise HTTPException(403, "Registration closed")
        account = create_reader(s, data)
        s.commit()
        return {"id": "reader-" + account.id, "role": "reader", "username": data.username}

    @app.patch("/admin/users/{user_id}")
    def edit_account(user_id: str, data: RoleAssignment, u=Depends(manager), s=Depends(db)):
        if u.role != "super_admin":
            member = s.get(User, user_id)
            if not member or member.role in ("super_admin", "admin") or member.role != data.role or member.verified != data.verified:
                raise HTTPException(403, "Super Admin required")
            if member.active != data.active:
                s.execute(delete(Session).where(Session.user_id == user_id))
                member.active = data.active
                s.commit()
            return {"id": member.id, "active": member.active}
        if user_id.startswith("reader-"):
            reader = s.get(ReaderAccount, user_id[7:])
            if not reader:
                raise HTTPException(404, "Reader not found")
            if data.role != "reader":
                raise HTTPException(409, "Review a submitted application first")
            if not data.active:
                s.execute(delete(ReaderSession).where(ReaderSession.reader_id == reader.id))
                s.merge(ReaderBlock(reader_id=reader.id))
            else:
                s.execute(delete(ReaderBlock).where(ReaderBlock.reader_id == reader.id))
            s.commit()
            return {"id": user_id, "role": "reader", "active": data.active}
        target = s.get(User, user_id)
        if not target:
            raise HTTPException(404, "User not found")
        if target.id == u.id or target.role == "super_admin":
            raise HTTPException(409, "Protected account")
        if target.role != data.role:
            raise HTTPException(409, "Review a submitted application first")
        if data.verified and data.role in ("contributor", "reporter") and (
                not data.display_name.strip()):
            raise HTTPException(422, "Provide display name")
        if (target.verified, target.active) != (data.verified, data.active):
            s.execute(delete(Session).where(Session.user_id == target.id))
        target.verified, target.active = data.verified, data.active
        s.merge(ReporterProfile(user_id=target.id, display_name=data.display_name.strip(),
                                district=data.district.strip(), organization=data.organization.strip()))
        s.commit()
        return {"id": target.id, "role": target.role, "active": target.active,
                "verified": target.verified}


    @app.get("/articles")
    def articles(feed: Literal["all", "breaking", "local", "home", "for_you", "latest", "national", "international"] = "all", district: str = "",
                 topic: str = "", s=Depends(db)):
        q = select(Article).where(Article.status == "published")
        if feed == "breaking":
            q = q.join(ArticlePresentation).where(ArticlePresentation.breaking_until > int(time.time()))
        if feed in ("local", "national", "international"):
            q = q.where(Article.scope == feed)
        if feed == "local":
            if not district.strip():
                raise HTTPException(422, "Choose a district for local news")
            q = q.where(func.lower(Article.district) == district.strip().lower())
        if feed == "for_you":
            matches = []
            if district.strip():
                matches.append(Article.district.ilike(district.strip()))
            if topic.strip():
                matches.append(Article.category.ilike(topic.strip()))
            if matches:
                q = q.where(or_(*matches))
        order = [Article.published_at.desc(), Article.id] if feed in ("latest", "breaking") else [Article.importance.desc(), Article.published_at.desc(), Article.id]
        return [article_json(a) for a in s.scalars(q.order_by(*order).limit(100))]

    @app.get("/articles/{article_id}")
    def article(article_id: str, s=Depends(db)):
        a = s.get(Article, article_id)
        if not a or a.status != "published":
            raise HTTPException(404, "Published article not found")
        return article_json(a)

    @app.get("/articles/{article_id}/audio")
    def audio(article_id: str, s=Depends(db)):
        a = s.get(Article, article_id)
        if not a or a.status != "published" or not a.audio_file:
            raise HTTPException(404, "Narration not found")
        audio = s.get(ArticleAudio, a.id)
        if audio:
            return Response(audio.content, media_type=audio.mime)
        return FileResponse(media / a.audio_file)

    @app.post("/assistant/search")
    def search(data: Search, s=Depends(db)):
        terms = data.query.strip().lower().split()[:12]
        if not terms:
            raise HTTPException(422, "Enter a search query")
        if any(t in terms for t in ("dotm", "license", "licence", "यातायात")):
            terms += ["dotm", "transport", "license", "यातायात"]
        admission = ("bharna", "bharnaa", "भर्ना", "admission", "admissions", "enrollment", "enrolment")
        if any(term in admission for term in terms):
            terms += list(admission)
        matches = []
        for term in terms:
            term = term.replace("%", "\\%").replace("_", "\\_")
            matches += [column.ilike(f"%{term}%", escape="\\") for column in
                        (Article.title, Article.summary, Article.body, Article.category)]
        results = s.scalars(select(Article).where(Article.status == "published", or_(*matches))
                            .order_by(Article.published_at.desc()).limit(30))
        return {"mode": "database_search", "answer": None,
                "message": "Published news search. AI-generated answers are not connected yet.",
                "articles": [article_json(a) for a in results]}

    @app.post("/newsroom/location")
    def coverage(point: Point, u=Depends(contributor)):
        return locate(point.lat, point.lon)

    def dispatch(s, a, user, action):
        if action == "draft":
            return
        if action == "publish" and (user.role not in ("editor", "senior_editor") or
                                    (a.scope != "local" and user.role != "senior_editor")):
            raise HTTPException(403, "Send this story for editorial review instead.")
        if a.scope == "local" and (not a.place or a.place.lat is None or a.place.lon is None):
            # Already queued stories from older versions retain their original coverage.
            if a.status != "submitted" or not a.district.strip():
                raise HTTPException(422, "Use the event location before sending local news.")
        if action == "publish":
            a.status = "published"
            a.published_at = int(time.time())
            reason = "Published directly by the author as " + user.role
        else:
            a.status = "submitted"
            reason = "Submitted for editorial review"
        s.add(Review(article_id=a.id, actor_id=user.id, decision=action, reason=reason))

    @app.post("/contributions", status_code=201)
    def create(data: Draft, action: Literal["draft", "submit", "publish"] = "draft",
               u=Depends(contributor), s=Depends(db)):
        a = Article(**data.model_dump(exclude={"images", "references", "place", "event_time"}),
                    author_id=u.id, id=str(uuid4()), event_time=time.strftime("%Y-%m-%d %H:%M NPT", time.gmtime(time.time()+20700)))
        if data.place:
            a.place = StoryPlace(**data.place.model_dump())
        s.add(a)
        s.flush()
        a.presentation = ArticlePresentation(images=store_photos(s, a, data),
                                             references=[r.model_dump(mode="json") for r in data.references])
        dispatch(s, a, u, action)
        s.commit()
        return article_json(a)

    @app.get("/contributions")
    def mine(u=Depends(contributor), s=Depends(db)):
        notes = {r.article_id: r.reason for r in s.scalars(
            select(Review).join(Article).where(Article.author_id == u.id,
            Review.decision.in_(["return", "reject"])).order_by(Review.timestamp, Review.id))}
        return [{**article_json(a), "review_note": notes.get(a.id, "") if a.status in ("returned", "rejected") else ""}
                for a in s.scalars(select(Article).where(Article.author_id == u.id))]

    @app.put("/contributions/{article_id}")
    def update(article_id: str, data: Draft, action: Literal["draft", "submit", "publish"] = "draft",
               u=Depends(contributor), s=Depends(db)):
        a = own_draft(s, article_id, u)
        for key, value in data.model_dump(exclude={"images", "references", "place", "event_time"}).items():
            setattr(a, key, value)
        if a.presentation is None:
            a.presentation = ArticlePresentation()
        a.place = StoryPlace(**data.place.model_dump()) if data.place else None
        a.presentation.images = store_photos(s, a, data)
        a.presentation.references = [r.model_dump(mode="json") for r in data.references]
        dispatch(s, a, u, action)
        s.commit()
        return article_json(a)

    @app.post("/contributions/{article_id}/audio")
    async def upload(article_id: str, file: UploadFile, u=Depends(contributor), s=Depends(db)):
        a = own_draft(s, article_id, u)
        data = await file.read(20 * 1024 * 1024 + 1)
        await file.close()
        if len(data) > 20 * 1024 * 1024:
            raise HTTPException(413, "Audio must be 20 MB or smaller")
        ext = Path(file.filename or "").suffix.lower()
        valid = ((ext in (".m4a", ".mp4") and data[4:8] == b"ftyp") or
                 (ext == ".wav" and data[:4] == b"RIFF" and data[8:12] == b"WAVE") or
                 (ext == ".mp3" and (data[:3] == b"ID3" or (len(data) > 1 and data[0] == 255 and data[1] & 224 == 224))))
        if not valid:
            raise HTTPException(422, "Upload an M4A, MP3 or WAV audio file")
        filename = str(uuid4()) + ext
        if engine.dialect.name == "postgresql":
            mime = {".mp3":"audio/mpeg",".wav":"audio/wav"}.get(ext,"audio/mp4")
            s.merge(ArticleAudio(article_id=a.id, content=data, mime=mime))
            a.audio_file = filename
            s.commit()
            return {"status": "uploaded", "bytes": len(data)}
        old = a.audio_file
        path = media / filename
        path.write_bytes(data)
        try:
            a.audio_file = filename
            s.commit()
        except Exception:
            path.unlink(missing_ok=True)
            raise
        if old:
            (media / old).unlink(missing_ok=True)
        return {"status": "uploaded", "bytes": len(data)}

    @app.post("/contributions/{article_id}/submit")
    def submit(article_id: str, u=Depends(contributor), s=Depends(db)):
        a = own_draft(s, article_id, u)
        dispatch(s, a, u, "submit")
        s.commit()
        return article_json(a)

    @app.post("/contributions/{article_id}/publish")
    def publish_own(article_id: str, u=Depends(editor), s=Depends(db)):
        a = s.get(Article, article_id, with_for_update=True)
        if not a or a.author_id != u.id:
            raise HTTPException(404, "Story unavailable")
        if a.status not in ("draft", "returned", "submitted"):
            raise HTTPException(409, "This story has already been decided.")
        dispatch(s, a, u, "publish")
        s.commit()
        return article_json(a)

    @app.get("/editorial/queue")
    def queue(u=Depends(editor), s=Depends(db)):
        rows = s.execute(select(Article, ReporterProfile.display_name)
                         .outerjoin(ReporterProfile, ReporterProfile.user_id == Article.author_id)
                         .where(Article.status == "submitted"))
        return [{**article_json(a), "own": a.author_id == u.id, "author": name or "News desk"} for a, name in rows]

    @app.get("/editorial/my-decisions")
    def my_decisions(u=Depends(editor), s=Depends(db)):
        rows = s.execute(select(Article, Review).join(Review, Review.article_id == Article.id)
                         .where(Review.actor_id == u.id, Review.decision.in_(["publish", "return", "reject"]))
                         .order_by(Review.timestamp.desc(), Review.id.desc()).limit(100))
        return [{**article_json(a), "decision": r.decision, "review_note": r.reason,
                 "reviewed_at": r.timestamp} for a, r in rows]

    @app.get("/editorial/{article_id}/audio")
    def review_audio(article_id: str, u=Depends(editor), s=Depends(db)):
        a = s.get(Article, article_id)
        if not a or not a.audio_file:
            raise HTTPException(404, "No uploaded narration")
        audio = s.get(ArticleAudio, a.id)
        if audio:
            return Response(audio.content, media_type=audio.mime)
        return FileResponse(media / a.audio_file)

    @app.post("/editorial/{article_id}/decision")
    def decision(article_id: str, data: Decision, u=Depends(editor), s=Depends(db)):
        a = s.get(Article, article_id)
        if not a:
            raise HTTPException(404, "Article not found")
        if a.author_id == u.id:
            raise HTTPException(403, "You cannot review your own article")
        if a.status != "submitted":
            raise HTTPException(409, "Article is not awaiting review")
        if data.action == "publish":
            if data.scope != "local" and u.role != "senior_editor":
                raise HTTPException(403, "A senior editor must publish national or international stories")
            if data.scope == "local" and (a.scope != "local" or not a.district.strip()):
                raise HTTPException(422, "Return this story for local details before local publication")
        status = {"publish": "published", "return": "returned", "reject": "rejected"}[data.action]
        changed = s.execute(sql_update(Article).where(Article.id == a.id,
                            Article.status == "submitted").values(status=status))
        if not changed.rowcount:
            raise HTTPException(409, "Another editor already reviewed this story")
        if data.action == "publish":
            a.scope, a.importance = data.scope, data.importance
            if a.scope != "local":
                a.place = None
                a.district = a.ward = ""
            a.published_at = int(time.time())
            if a.presentation is None:
                a.presentation = ArticlePresentation()
            a.presentation.breaking_until = a.published_at + data.breaking_hours * 3600 if data.breaking_hours else 0
        s.add(Review(article_id=a.id, actor_id=u.id, decision=data.action, reason=data.reason))
        s.commit()
        return article_json(a)

    # The static edition also works without a server. Only this local endpoint
    # augments it with published, non-demo articles from the newsroom.
    @app.get("/reader-feed.json", include_in_schema=False)
    def public_reader_feed(s=Depends(db)):
        q = select(Article).where(Article.status == "published", Article.is_demo.is_(False))
        q = q.order_by(Article.importance.desc(), Article.published_at.desc(), Article.id)
        return [article_json(article) for article in s.scalars(q.limit(100))]

    @app.get("/reader-config.json", include_in_schema=False)
    def reader_config(s=Depends(db)):
        return {"control": "/control/", "reader_auth": True, "unified": True, "usernames": True, "editor_docs": True, "role_documents": True, "story_opens": True, "email_verification": True, "google": bool(google_signin.client_id()), "password_signup": bool(email_codes.settings()), **signup_options(s)}

    app.mount("/control", StaticFiles(directory=Path(__file__).resolve().parents[1] / "control",
                                    html=True), name="control")
    portal = Path(__file__).resolve().parents[2] / "web" / "dist"
    @app.get("/story-images/{photo_id}")
    def story_photo(photo_id: str, authorization: str = Header(default=""), s=Depends(db)):
        a = s.scalar(select(Article).join(StoryPhoto).where(StoryPhoto.id == photo_id))
        if not a:
            raise HTTPException(404, "Photo unavailable")
        public = a.status == "published"
        if not public:
            user = identity(authorization, s)
            if user.id != a.author_id and not (a.status == "submitted" and user.verified and
                    user.role in ("editor", "senior_editor")):
                raise HTTPException(403, "Photo unavailable")
        return Response(s.get(StoryPhoto, photo_id).jpeg, media_type="image/jpeg",
                        headers={"Cache-Control": "public, max-age=86400" if public else "private, no-store"})

    static_stories = portal / "stories.json"
    known = {item["id"] for item in json.loads(static_stories.read_text("utf8"))} if static_stories.exists() else set()

    def poster_staff(u=Depends(identity)):
        if not u.verified or u.role not in ("editor", "senior_editor", "admin", "super_admin"):
            raise HTTPException(403, "Poster editor access required")
        return u

    def visible_stories(u):
        published = Article.status == "published"
        if u.role in ("editor", "senior_editor"):
            return or_(published, Article.status == "submitted", Article.author_id == u.id)
        return published

    @app.get("/posters")
    def poster_sources(u=Depends(poster_staff), s=Depends(db)):
        rows = s.scalars(select(Article).where(visible_stories(u), Article.is_demo.is_(False))
                         .order_by(Article.published_at.desc(), Article.title))
        return [dict(id=a.id, title=a.title, status=a.status, district=a.district,
                     published_at=a.published_at, summary=a.summary, event_time=a.event_time,
                     images=a.presentation.images if a.presentation else []) for a in rows]

    def poster_key(story: str, layout: Literal["portrait", "landscape"], u=Depends(poster_staff), s=Depends(db)):
        if story not in known and not s.scalar(select(Article.id).where(
                Article.id == story, visible_stories(u), Article.is_demo.is_(False))):
            raise HTTPException(404, "Story unavailable")
        return (u.id, story, layout)

    @app.get("/posters/{story}/{layout}")
    def poster_settings(key=Depends(poster_key), s=Depends(db)):
        item = s.get(SavedPoster, key)
        return dict(settings=item.settings, updated=item.updated) if item else {"settings": None}

    @app.get("/posters/{story}/{layout}/png")
    def poster_file(key=Depends(poster_key), s=Depends(db)):
        item = s.get(SavedPoster, key)
        if not item:
            raise HTTPException(404, "Poster not saved")
        return Response(item.image, media_type="image/png", headers={"Cache-Control":"private, no-store",
                        "Content-Disposition": 'attachment; filename="Arko-poster.png"'})

    @app.put("/posters/{story}/{layout}")
    def save_poster(settings: str = Form(...), image: UploadFile = File(...),
                    key=Depends(poster_key), s=Depends(db)):
        expected = (1080, 1920) if key[2] == "portrait" else (1200, 630)
        raw = image.file.read(9 * 1024 * 1024 + 1)
        if len(raw) > 9 * 1024 * 1024:
            raise HTTPException(413, "Image too large")
        try:
            data = PosterSettings.model_validate_json(settings)
            if not data.headline.strip():
                raise ValueError()
            if any(style.start >= style.end or style.end > len(data.headline) for style in data.styles):
                raise ValueError()
            with Image.open(BytesIO(raw), formats=["PNG"]) as pic:
                if pic.size != expected or pic.is_animated:
                    raise ValueError()
                pic.load()
                clean = BytesIO()
                pic.convert("RGB").save(clean, format="PNG", compress_level=2)
        except (ValueError, OSError, Image.DecompressionBombError, SyntaxError):
            raise HTTPException(422, "Check poster fields and PNG dimensions")
        updated = int(time.time())
        s.merge(SavedPoster(owner=key[0], story=key[1], layout=key[2], updated=updated,
                            settings=data.model_dump(), image=clean.getvalue()))
        s.commit()
        return {"updated":updated}

    def today():
        return int((time.time() + 20700) // 86400)

    @app.post("/story-opens/{story}")
    def opened(story: str, guard=Depends(reader_guard), s=Depends(db)):
        if story not in known and not s.scalar(select(Article.id).where(
                Article.id == story, Article.status == "published", Article.is_demo.is_(False))):
            raise HTTPException(404, "Story unavailable")
        day = today()
        increment = sql_update(StoryOpens).where(StoryOpens.day == day, StoryOpens.story == story).values(
            opens=StoryOpens.opens + 1)
        if not s.execute(increment).rowcount:
            s.execute(delete(StoryOpens).where(StoryOpens.day < day - 6))
            s.add(StoryOpens(day=day, story=story))
            try:
                s.flush()
            except IntegrityError:
                s.rollback()
                s.execute(increment)
        s.commit()
        return {"counted": True}

    @app.get("/story-opens")
    def most_read(s=Depends(db)):
        return dict(s.execute(select(StoryOpens.story, func.sum(StoryOpens.opens)).where(
            StoryOpens.day >= today() - 6).group_by(StoryOpens.story)).all())

    # Keep manually added offices and seed missing public directory entries once.
    if (portal / "office-links.json").is_file():
        with sessions() as session:
            known_links = set(session.scalars(select(OfficeLink.url)))
            for name, nepali, level, province, district, link, kind in json.loads(
                    (portal / "office-links.json").read_text("utf8")):
                if link not in known_links:
                    session.add(OfficeLink(url=link, name=name, nepali=nepali, level=level,
                                           province=province, district=district, kind=kind))
                    known_links.add(link)
            session.commit()

        @app.get("/office-links.json")
        def offices(s=Depends(db)):
            rows = s.scalars(select(OfficeLink).order_by(OfficeLink.name))
            return [[r.name, r.nepali, r.level, r.province, r.district, r.url, r.kind] for r in rows
                    if re.fullmatch(r"https://[a-zA-Z0-9.-]+[.]gov[.]np/[^\s]*", r.url)]

    if (portal / "index.html").is_file():
        from .bulk_notices import mount_bulk
        mount_bulk(app, db, identity, Bulletin)
        from .notices import mount_notices
        def registered_user(digest=Depends(reader_guard), s=Depends(db)):
            return web_staff(s, digest) or reader_identity(digest, s)

        mount_notices(app, db, contributor, editor, Bulletin, portal, NoticeState, registered_user, NoticeAttachment,
                      AgreementAcceptance, notice_acceptance)
        app.mount("/", StaticFiles(directory=portal, html=True), name="reader")
    return app
