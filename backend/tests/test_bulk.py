import hashlib,time
from datetime import date
from fastapi.testclient import TestClient
from news_api.main import create_app,User,Session
from news_api.bulk_notices import cutoff

def test_bulk(tmp_path):
    app=create_app(f"sqlite:///{tmp_path/'bulk.db'}",tmp_path/'files')
    with app.state.sessions() as s:
        for role in ['reader','contributor','editor','senior_editor','super_admin','admin']:
            u=User(email=role+'@test.local',role=role,password='unused',verified=True)
            s.add(u);s.flush()
            s.add(Session(token_hash=hashlib.sha256(role.encode()).hexdigest(),user_id=u.id,expires=int(time.time())+3600))
        s.commit()
    with TestClient(app) as c:
        def auth(role):return {'Authorization':'Bearer '+role}
        row=dict(source='ktm-assembly-20',title='परीक्षण',date=cutoff(),topic='Education',url='https://kathmandu.gov.np/np/notices/test')
        path='/newsroom/import-notices/'
        for mode in ('preview','submit'):
            assert c.post(path+mode,json=[row]).status_code==401
            for role in ('reader','contributor','admin'):
                assert c.post(path+mode,json=[row],headers=auth(role)).status_code==403
        for role in ('editor','senior_editor','super_admin'):
            assert c.post(path+'preview',json=[row],headers=auth(role)).json()['count']==1
        assert c.post(path+'submit',json=[dict(row,url='https://example.org')],headers=auth('editor')).status_code==422
        assert c.post(path+'submit',json=[row,row],headers=auth('editor')).json()['count']==1
        assert c.post(path+'submit',json=[row],headers=auth('editor')).json()['duplicates']==1
        assert not c.get('/notices.json').json()
        item=c.get('/newsroom/notices',headers=auth('senior_editor')).json()['items'][0]
        url='/newsroom/notices/'+item['id']+'/decision'
        assert c.post(url,json={'action':'publish'},headers=auth('editor')).status_code==403
        assert c.post(url,json={'action':'publish'},headers=auth('senior_editor')).status_code==200
        assert len(c.get('/notices.json').json())==1
