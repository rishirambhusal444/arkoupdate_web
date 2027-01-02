from fastapi.testclient import TestClient
from news_api.hosted import provision
from news_api.main import create_app
import secrets

def test_hosted_publication(tmp_path):
    app=create_app(f"sqlite:///{tmp_path/'test.db'}", tmp_path/'media')
    credentials=[('publisher','editor',secrets.token_hex(20)),
                 ('reviewer','senior_editor',secrets.token_hex(20))]
    with app.state.sessions() as s:
        provision(s, credentials)
        provision(s, credentials)
    with TestClient(app) as client:
        headers=[]
        for name,role,pw in credentials:
            result=client.post('/reader-auth/login',headers={'X-Arko-Reader':'1'},
                               json={'email':name,'password':pw})
            assert result.status_code==200
            claim=client.post('/auth/claim',headers={'X-Arko-Reader':'1'})
            assert claim.json()['role']==role
            headers.append({'Authorization':'Bearer '+claim.json()['token']})
        author,reviewer=headers
        story=client.post('/contributions',headers=author,json={
            'title':'Newsroom publishing test','summary':'Test the online workflow.',
            'body':'This article stays inside an isolated test database.',
            'place':{'lat':27.7,'lon':85.32},'category':'Transport','source':'Verified test source',
            'event_time':'2026-09-29'})
        assert story.status_code==201
        key=story.json()['id']
        assert client.post(f'/contributions/{key}/submit',headers=author).status_code==200
        assert client.get('/reader-feed.json').json()==[]
        decision={'action':'publish','reason':'Evidence checked','importance':5,'scope':'national'}
        assert client.post(f'/editorial/{key}/decision',headers=reviewer,json=decision).status_code==200
        assert client.get('/reader-feed.json').json()[0]['id']==key

def test_google_signup_respects_later_admin_changes(tmp_path, monkeypatch):
    from news_api.hosted import enable_google_readers_once, SignupOptions
    app = create_app(f"sqlite:///{tmp_path/'google.db'}", tmp_path/'media')
    with app.state.sessions() as s:
        provision(s, [('publisher','editor',secrets.token_hex(20))])
        monkeypatch.setenv("ARKO_GOOGLE_CLIENT_ID", "123-test.apps.googleusercontent.com")
        enable_google_readers_once(s)
        options = s.get(SignupOptions, 1)
        assert options.readers and not options.applications
        options.readers = False
        s.commit()
        enable_google_readers_once(s)
        assert not s.get(SignupOptions, 1).readers


def test_role_applications_open_once_and_admin_can_close_them(tmp_path):
    from news_api.hosted import enable_role_applications_once, SignupOptions
    app = create_app(f"sqlite:///{tmp_path/'roles.db'}", tmp_path/'media')
    with app.state.sessions() as s:
        provision(s, [('publisher', 'editor', secrets.token_hex(20))])
        enable_role_applications_once(s)
        assert s.get(SignupOptions, 1).applications
        s.get(SignupOptions, 1).applications = False
        s.commit()
        enable_role_applications_once(s)
        assert not s.get(SignupOptions, 1).applications


def test_verified_google_owner_promotion_is_single_use(tmp_path, monkeypatch):
    from sqlalchemy import select
    from news_api.hosted import promote_verified_google_owner_once
    from news_api.main import ReaderAccount, GoogleLink, User, ReaderSession
    app = create_app(f"sqlite:///{tmp_path/'owner.db'}", tmp_path/'media')
    email = "owner@example.com"
    monkeypatch.setenv("ARKO_OWNER_GOOGLE_EMAIL", email)
    with app.state.sessions() as s:
        reader = ReaderAccount(email=email, password="google-only:")
        s.add(reader)
        s.flush()
        reader_id = reader.id
        s.add(GoogleLink(subject="verified-google-subject", account_id=reader_id))
        s.add(ReaderSession(digest="old-reader-session", reader_id=reader_id, expires=9999999999))
        s.commit()
        promote_verified_google_owner_once(s)
        promote_verified_google_owner_once(s)
        owner = s.scalar(select(User).where(User.email == email))
        assert owner and owner.id == reader_id and owner.role == "super_admin"
        assert owner.verified and owner.active
        assert s.get(ReaderAccount, reader_id) is None
        assert s.get(ReaderSession, "old-reader-session") is None
        assert s.get(GoogleLink, "verified-google-subject").account_id == reader_id


def test_owner_promotion_rejects_unlinked_reader(tmp_path, monkeypatch):
    from news_api.hosted import promote_verified_google_owner_once
    from news_api.main import ReaderAccount
    import pytest
    app = create_app(f"sqlite:///{tmp_path/'unlinked.db'}", tmp_path/'media')
    monkeypatch.setenv("ARKO_OWNER_GOOGLE_EMAIL", "unlinked@example.com")
    with app.state.sessions() as s:
        s.add(ReaderAccount(email="unlinked@example.com", password="google-only:"))
        s.commit()
        with pytest.raises(RuntimeError, match="Google-linked reader"):
            promote_verified_google_owner_once(s)
