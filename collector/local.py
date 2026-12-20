"""Windows local daily job and loopback-only reader launcher."""
import sqlite3, datetime, json, os, socket, subprocess, sys, time, traceback, webbrowser
from pathlib import Path
import collect

base = Path(__file__).resolve().parent
cache = base.parent / '.cache'
state = base / 'state'
state.mkdir(exist_ok=True)
php = Path(os.environ.get('ARKO_PHP', cache / 'php/php.exe'))
command = [str(php), '-d', 'extension_dir='+str(php.parent/'ext'), '-d', 'extension=pdo_sqlite']
database = cache/'board10.sqlite' if (cache/'board10.sqlite').exists() else state/'board.sqlite'
env = dict(os.environ, ARKO_DSN='sqlite:'+str(database), ARKO_TOKEN='')
api = command+[str(base/'php/public/notices.php')]


def send(batch):
    payload=json.dumps([json.loads(r[1]) for r in batch]).encode()
    result=subprocess.run(api+['--import'],env=env,input=payload,capture_output=True,check=True,timeout=40)
    return json.loads(result.stdout)


def export_and_sync():
    raw=subprocess.run(api+['--export'],env=env,capture_output=True,check=True,timeout=40).stdout
    rows=json.loads(raw)
    if not isinstance(rows,list):
        raise RuntimeError('Unable to export local board')
    tmp=state/'notices.tmp'
    tmp.write_bytes(raw)
    tmp.replace(state/'notices.json')
    print('JSON export',len(rows),'notices',len(raw),'bytes',flush=True)
    endpoint=os.environ.get('ARKO_ENDPOINT','').strip()
    if not endpoint:
        print('Online sync not configured')
        return
    if not endpoint.startswith('https://'):
        raise ValueError('Online sync requires HTTPS')
    today=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5,minutes=45))).date()
    path=state/('queue-'+collect.hashlib.sha256(endpoint.encode()).hexdigest()[:12]+'.sqlite')
    with sqlite3.connect(path) as db:
        collect.prepare(db,today)
        collect.enqueue(db,[{k:r[k] for k in ('source','title','date','url','topic')} for r in rows],today)
        collect.upload(db,endpoint,os.getenv('ARKO_TOKEN',''))
    db.close()
    print('Online sync complete')


def serve():
    with socket.socket() as sock:
        if sock.connect_ex(('127.0.0.1',8170)):
            proc=subprocess.Popen(command+['-S','127.0.0.1:8170','-t',str(base/'php/public')],
                env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW)
            time.sleep(1)
            if proc.poll() is not None:
                raise RuntimeError("Local PHP could not start")
    webbrowser.open('http://127.0.0.1:8170/#notices')


if __name__=='__main__':
    if '--open' in sys.argv:
        serve()
    else:
        import msvcrt
        lock=(state/'run.lock').open('a+b')
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            sys.exit(3)
        with (state/'last-run.log').open('w',encoding='utf8') as log:
            sys.stdout=sys.stderr=log
            try:
                print('Started',datetime.datetime.now().isoformat(),flush=True)
                subprocess.run(api,env=env,check=True,timeout=40)
                code=collect.main(send)
                export_and_sync()
                print('Finished',datetime.datetime.now().isoformat(),'exit',code)
            except Exception:
                traceback.print_exc()
                code=1
        sys.exit(code)
