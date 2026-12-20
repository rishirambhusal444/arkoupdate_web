import datetime as dt, json, secrets, subprocess, tempfile, time
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from pathlib import Path
import local

def check():
    token=secrets.token_hex(32)
    base='http://127.0.0.1:8179/'
    def post(rows,mode='preview',key=token,expected=200):
        req=Request(base+'notices.php?import='+mode,data=json.dumps(rows,ensure_ascii=False).encode(),
                    headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'})
        try:
            with urlopen(req) as r:
                assert expected==r.status
                return json.load(r)
        except HTTPError as e:
            assert expected==e.code, e.code
    def read():return json.load(urlopen(base+'notices.php'))
    with tempfile.TemporaryDirectory() as tmp:
        env=dict(local.env, ARKO_DSN='sqlite:'+str(Path(tmp)/'test.db'), ARKO_IMPORT_TOKEN=token)
        server=subprocess.Popen(local.command+['-S','127.0.0.1:8179','-t',str(local.base/'php/public')],env=env,stderr=subprocess.DEVNULL)
        try:
            time.sleep(1)
            assert server.poll() is None
            assert b'Preview notices' in urlopen(base+'import.html').read()
            today=dt.datetime.now(dt.timezone(dt.timedelta(hours=5,minutes=45))).date().isoformat()
            row=dict(source='ktm-assembly-20',date=today,topic='Education',title='नमुना',url='https://kathmandu.gov.np/np/notices/test')
            batch=[dict(row,url=row['url']+str(n)) for n in range(101)]
            post(batch,key='wrong',expected=401)
            post(batch+[dict(row,url='https://example.org/test')],'publish',expected=422)
            rows=batch+[batch[0],dict(row,date='2001-01-01')]
            result=post(rows)
            assert result['expired']==result['duplicates']==1 and len(result['items'])==101
            assert read()==[]
            assert post(rows,'publish')['inserted']==101
            assert post(rows,'publish')['inserted']==0 and len(read())==101
            print('Manual import passed')
            snapshot=local.state/'notices.json'
            if snapshot.exists():
                data=json.loads(snapshot.read_text('utf8'))
                if data:
                    count=len(post(data)['items'])
                    assert post(data,'publish')['inserted']==count
                    print('Snapshot published to isolated test database:',count)
        finally:
            server.terminate()
            server.wait()

if __name__=='__main__':check()
