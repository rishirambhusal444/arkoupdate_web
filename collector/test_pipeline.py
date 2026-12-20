import os, subprocess, time, secrets, tempfile
from collect import *
from urllib.request import urlopen

def test(php, extension_dir):
    token=secrets.token_hex(32)
    now=dt.datetime.now(dt.timezone(dt.timedelta(hours=5,minutes=45))).date()
    url='http://127.0.0.1:8171/notices.php'
    with tempfile.TemporaryDirectory() as tmp:
        env=dict(os.environ,ARKO_TOKEN=token,ARKO_DSN='sqlite:'+str(Path(tmp)/'board.db'))
        server=subprocess.Popen([php,'-d','extension_dir='+extension_dir,'-d','extension=pdo_sqlite','-S','127.0.0.1:8171','-t',str(ROOT/'php/public')],env=env,stderr=subprocess.DEVNULL)
        try:
            time.sleep(1)
            assert server.poll() is None
            db=sqlite3.connect(':memory:')
            prepare(db,now)
            rows=json.loads(Path(sys.argv[3]).read_text('utf8'))
            assert rows
            assert enqueue(db,rows,now)==len(rows)
            assert enqueue(db,rows,now)==0
            assert enqueue(db,[dict(rows[0],url=rows[0]['url']+'x',date=(now-dt.timedelta(days=7)).isoformat())],now)==0
            try:
                upload(db,url,'x'*64)
                raise AssertionError('unauthorized')
            except HTTPError as e:
                assert e.code==401
            upload(db,url,token)
            db.execute('DELETE FROM queue')
            enqueue(db,rows,now)
            upload(db,url,token)
            active=json.load(urlopen(url))
            assert len(active)==len(rows)
            assert {r['url'] for r in active}=={r['url'] for r in rows}
            assert all(r['office'] and r['topic'] for r in active)
            print('Verified',len(active),'official links')
            with sqlite3.connect(Path(tmp)/'board.db') as conn:
                conn.execute("UPDATE arko_notices SET published='2000-01-01'")
            conn.close()
            assert json.load(urlopen(url))==[]
            print('Expiry OK')
        finally:
            server.terminate()
            server.wait()

if __name__=='__main__':
    test(*sys.argv[1:3])
