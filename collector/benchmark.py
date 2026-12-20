"""Measure listing downloads and parsing. Does not publish or change collector state."""
from concurrent.futures import ThreadPoolExecutor
import time,json
from collect import SITES,listing,parse,ROOT,urlsplit

def check(key):
    start=time.perf_counter()
    try:
        data=listing(key)
        rows=parse(key,data)
        return dict(key=key,seconds=round(time.perf_counter()-start,2),dated=len(rows),bytes=len(data))
    except Exception as e:
        return dict(key=key,seconds=round(time.perf_counter()-start,2),error=str(e))

if __name__=='__main__':
    assert len(set(urlsplit(v['url']).hostname for v in SITES.values()))==len(SITES)
    report=[]
    for workers in (1,4):
        start=time.perf_counter()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            checks=list(pool.map(check,SITES))
        report.append(dict(workers=workers,seconds=round(time.perf_counter()-start,2),checks=checks))
        print(report[-1],flush=True)
        if workers==1:time.sleep(12)
    (ROOT/'state').mkdir(exist_ok=True)
    (ROOT/'state/benchmark.json').write_text(json.dumps(report,indent=2),'utf8')
