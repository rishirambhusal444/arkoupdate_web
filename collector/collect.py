"""Once-daily Arko notice collector. No documents or images are downloaded."""
import argparse, datetime as dt, json, os, re, sqlite3, hashlib, sys
from pathlib import Path
from urllib.parse import urlsplit, urljoin
from urllib.request import Request
from urllib.robotparser import RobotFileParser
from urllib.error import HTTPError, URLError
from time import sleep, perf_counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import nepali_datetime as bs
from bs4 import BeautifulSoup
from source_check import allowed_link, fetch, AGENT, NoRedirect, build_opener
from notice_topics import suggest_topic

ROOT = Path(__file__).resolve().parent
SITES = json.loads((ROOT/'php/sources.json').read_text('utf8'))
MONTHS = {name:i for i, names in enumerate(
    ['वैशाख बैशाख','जेठ ज्येष्ठ','असार आषाढ','साउन श्रावण','भदौ भाद्र','असोज आश्विन','कार्तिक कात्तिक',
     'मंसिर मङ्सिर मङ्सीर','पुस पुष पौष','माघ','फागुन फाल्गुन','चैत चैत्र'],1) for name in names.split()}


def publication(value):
    value = ' '.join(value.replace(',', ' ').split())
    if re.fullmatch(r'\d{4}[-/]\d{1,2}[-/]\d{1,2}',value):
        y,m,d = map(int,re.split('[-/]',value))
    else:
        day,month,year = value.split()
        y,m,d = int(year), MONTHS[month], int(day)
    if not 2070 <= y <= 2100:
        raise ValueError('Unexpected BS year')
    return bs.date(y,m,d).to_datetime_date()


def listing(key):
    index = SITES[key]['url']
    policy = RobotFileParser()
    try:
        robots = fetch(urljoin(index,'/robots.txt'),128000).decode()
    except HTTPError as exc:
        if key=='police' and exc.code==302 and exc.headers.get('Location')=='/ne/robots.txt/':
            try:
                robots=fetch(urljoin(index,'/ne/robots.txt/'),128000).decode()
            except HTTPError as redirect:
                if redirect.code!=404:
                    raise
                robots=''
        elif exc.code==404:
            robots=''
        else:
            raise
    policy.parse(robots.splitlines())
    delay = policy.crawl_delay(AGENT) or 2
    if delay > 60 or policy.request_rate(AGENT) or not policy.can_fetch(AGENT,index):
        raise ValueError('Manual check required')
    sleep(max(2,delay))
    return fetch(index,3000000)


def read_listing(key):
    for attempt in range(3):
        try:
            return listing(key)
        except HTTPError as exc:
            if exc.code not in (502,503,504) or exc.headers.get('Retry-After') or attempt == 2:
                raise
        except (URLError, TimeoutError, ConnectionError):
            if attempt == 2:
                raise
        print(key, 'temporary connection failure, retrying', flush=True)
        sleep(10*(attempt+1))


def parse(key, data):
    site = SITES[key]
    page = BeautifulSoup(data.decode('utf8'),'html.parser')
    found = {}
    for a in page.select('a[href]'):
        url = allowed_link(site['url'],a['href'],site['prefix'])
        if not url or len(url)>1200:
            continue
        if key=='ktm-assembly-20' and not (a.find_parent('section') and a.h3):
            continue
        if key in ('argha-passport','police') and not a.find_parent('tr'):
            continue
        title = ' '.join((a.h6 or a.h3 or a).stripped_strings)
        if not 3<=len(title)<=500:
            continue
        container = a.find_parent('tr') or a.parent.parent
        dates = set()
        for field in container.stripped_strings:
            if field == title:
                continue
            try:
                dates.add(publication(field))
            except (ValueError,KeyError,OverflowError):
                continue
        if len(dates)!=1:
            continue
        topic,_ = suggest_topic(title)
        topic = {'Scholarships':'Education','Recruitment':'Jobs','Exam results':'Education',
                 'Sports':'Sports','Welfare':'Welfare','Budget':'Budget','Elections':'Elections','Procurement':'Procurement','Public holiday':'Services','Emergency assistance':'Emergency'}.get(topic,site['topic'])
        found[url.rstrip('/')]=dict(source=key,title=title,url=url,date=dates.pop().isoformat(),topic=topic)
    if not found:
        raise ValueError('No dated links recognized')
    return list(found.values())


def prepare(db, today):
    db.execute('CREATE TABLE IF NOT EXISTS queue(id TEXT PRIMARY KEY, published TEXT, payload TEXT)')
    db.execute('DELETE FROM queue WHERE published < ?',((today-dt.timedelta(days=6)).isoformat(),))
    db.commit()


def enqueue(db, rows, today):
    added = 0
    for row in rows:
        if 0 <= (today-dt.date.fromisoformat(row['date'])).days < 7:
            uid = hashlib.sha256(row['url'].rstrip('/').encode()).hexdigest()
            added += db.execute('INSERT OR IGNORE INTO queue VALUES(?,?,?)',
                     (uid,row['date'],json.dumps(row,ensure_ascii=False))).rowcount
    db.commit()
    return added


def upload(db, endpoint, token):
    site = urlsplit(endpoint)
    if not (site.scheme=='https' or (site.scheme=='http' and site.hostname=='127.0.0.1')) or len(token)<32:
        raise ValueError('Set ARKO_ENDPOINT and ARKO_TOKEN')
    def send(batch):
        req=Request(endpoint,json.dumps([json.loads(r[1]) for r in batch]).encode(),
                    {'Content-Type':'application/json','Authorization':'Bearer '+token})
        with build_opener(NoRedirect).open(req,timeout=25) as response:
            result=json.load(response)
        return result
    flush_queue(db,send)


def flush_queue(db,send):
    while True:
        batch=db.execute('SELECT id,payload FROM queue WHERE payload IS NOT NULL LIMIT 50').fetchall()
        if not batch:
            return
        result=send(batch)
        if result.get('accepted')!=len(batch):
            raise ValueError('Missing acknowledgement')
        db.executemany('UPDATE queue SET payload=NULL WHERE id=?',[(r[0],) for r in batch])
        db.commit()
        print('Acknowledged:',len(batch),'new on server:',result['inserted'])


SCOPES={'All':'Collect all','Municipality':'Municipalities only','Federal':'Federal offices only'}

def selected_sources(scope, disabled):
    if scope not in SCOPES:
        raise ValueError('Unknown collection scope')
    return [key for key,site in SITES.items()
            if key not in disabled and (scope=='All' or site['level']==scope)]

def main(local_send=None):
    cli=argparse.ArgumentParser()
    cli.add_argument('--send',action='store_true')
    cli.add_argument('--retry-only',action='store_true')
    cli.add_argument('--state',type=Path,default=ROOT/'state')
    cli.add_argument('--scope',choices=SCOPES,default='All')
    args=cli.parse_args()
    args.state.mkdir(parents=True,exist_ok=True)
    today=dt.datetime.now(dt.timezone(dt.timedelta(hours=5,minutes=45))).date()
    endpoint='local-php' if local_send else os.getenv('ARKO_ENDPOINT','')
    db=sqlite3.connect(args.state/('queue-'+hashlib.sha256(endpoint.encode()).hexdigest()[:12]+'.sqlite'))
    prepare(db,today)
    active=[]
    failures=0
    if not args.retry_only:
        disabled = set()
        preferences = args.state/'disabled.json'
        if local_send and preferences.exists():
            disabled = set(json.loads(preferences.read_text('utf8')))
        started=perf_counter()
        def check(key):
            return parse(key,read_listing(key))
        # Only distinct hosts run in parallel. SQLite stays on the calling thread.
        keys=selected_sources(args.scope, disabled)
        print('Scope',args.scope,len(keys),flush=True)
        for key in SITES.keys()-disabled-set(keys):
            print(key,'excluded',flush=True)
        hosts={urlsplit(SITES[k]['url']).hostname for k in keys}
        workers=4 if len(hosts)==len(keys) else 1
        for key in disabled:
            print(key,'paused',flush=True)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            tasks={pool.submit(check,k):k for k in keys}
            for task in as_completed(tasks):
                key=tasks[task]
                try:
                    rows=task.result()
                    fresh=[r for r in rows if 0<=(today-dt.date.fromisoformat(r['date'])).days<7]
                    active.extend(fresh)
                    print(key,'dated',len(rows),'in week',len(fresh),'new',enqueue(db,fresh,today),flush=True)
                except Exception as exc:
                    print(key,'check failed:',str(exc),file=sys.stderr)
                    failures+=1
        print('Check duration',round(perf_counter()-started,2),'seconds',flush=True)
        (args.state/'preview.json').write_text(json.dumps(active,ensure_ascii=False,indent=2),'utf8')
    if local_send:
        flush_queue(db,local_send)
    elif args.send:
        upload(db,endpoint,os.getenv('ARKO_TOKEN',''))
    print('Pending',db.execute('SELECT count(*) FROM queue WHERE payload IS NOT NULL').fetchone()[0])
    db.close()
    return int(bool(failures))


if __name__=='__main__':
    sys.exit(main())
