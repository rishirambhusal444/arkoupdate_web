"""Test the PHP-only ZIP with a temporary localhost site."""
from pathlib import Path
import sys, tempfile, subprocess, time, json, urllib.request, zipfile
root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    with zipfile.ZipFile(root/'outputs/Arko-PHP-JSON.zip') as archive:
        assert not any(name.endswith(('.py','.sqlite','.env')) for name in archive.namelist())
        archive.extractall(tmp)
    path=Path(tmp)/'notices.json'
    rows=json.loads(path.read_text('utf8'))
    assert rows
    path.write_text(json.dumps(rows+[rows[0],dict(rows[0],date='2000-01-01',url=rows[0]['url']+'old')]),'utf8')
    server=subprocess.Popen([sys.argv[1],'-n','-S','127.0.0.1:8173','-t',str(Path(tmp)/'public')],stderr=subprocess.DEVNULL)
    try:
        time.sleep(1)
        assert server.poll() is None
        url='http://127.0.0.1:8173/'
        assert json.load(urllib.request.urlopen(url+'notices.php'))==rows
        assert b'notices.php' in urllib.request.urlopen(url+'reader.js').read()
        assert not list(Path(tmp).rglob('*.sqlite'))
        print('PHP JSON board:',len(rows),'links, duplicate and expired rows excluded')
    finally:
        server.terminate()
        server.wait()
