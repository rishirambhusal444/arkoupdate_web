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
            'district':'Kathmandu','category':'Transport','source':'Verified test source',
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
