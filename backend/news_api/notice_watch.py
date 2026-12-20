"""Local newsroom monitor. Only request known public indexes and their robots rules."""
import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from threading import Lock
from time import time, sleep
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

from bs4 import BeautifulSoup
from fastapi import Depends, HTTPException
from sqlalchemy import select
from .source_check import AGENT, SITES, allowed_link, fetch, parse_listing

# Same office may cover several subjects. Read its highlighted links just once.
INDEXES = {key: cfg[0] for key, cfg in SITES.items()}
INDEXES.update({
    "donidcr-470": "https://donidcr.gov.np/",
    "moes-13705": "https://www.moest.gov.np/",
    "pokhara-282": "https://pokharamun.gov.np/",
    "gandaki-edd-85": "https://edd.gandaki.gov.np/",
    "bagmati-moial-554": "https://moial.bagamati.gov.np/",
    "immigration-460": "https://immigration.gov.np/",
    "dotm": "https://dotm.gov.np/category/publication/",
})
INTERVAL = 1800


def canonical(url):
    return url.rstrip("/")


def discover(key):
    index = INDEXES[key]
    rules = RobotFileParser()
    try:
        robots = fetch(urljoin(index, "/robots.txt"), 128000).decode("utf8")
    except HTTPError as exc:
        if exc.code != 404:
            raise
        robots = ""
    rules.parse(robots.splitlines())
    delay = rules.crawl_delay(AGENT) or 2
    if not rules.can_fetch(AGENT, index) or rules.request_rate(AGENT) or delay > 30:
        raise ValueError("Manual check required")
    sleep(max(2, delay))
    data = fetch(index, 3000000)
    if key in SITES:
        return [{"url": r["url"], "title": r["title"]} for r in parse_listing(key, data)]
    selector, prefix = {
        "pokhara-282": (".news-scroll a[href]", "/content/"),
        "immigration-460": ("marquee a[href]", "/detail/"),
    }.get(key, ("h3.item__title a[href]", "/content/"))
    found = {}
    for a in BeautifulSoup(data.decode("utf8"), "html.parser").select(selector):
        url = allowed_link(index, a["href"], prefix)
        title = " ".join(a.stripped_strings).strip()
        if url and title and urlsplit(url).path[len(prefix):].split("/")[0].isdigit():
            found[canonical(url)] = {"title": title[:240], "url": url}
    if not found:
        raise ValueError("No recognized links")
    return list(found.values())[:100]


def merge(previous, links, now):
    seen = set(previous.get("seen", []))
    alerts = list(previous.get("alerts", []))
    for row in links:
        key = canonical(row["url"])
        if previous.get("success") and key not in seen:
            alerts.append(dict(row, detected=now))
        seen.add(key)
    return dict(seen=sorted(seen), alerts=alerts[-250:], latest=links, success=now, attempted=now)


@asynccontextmanager
async def lifespan(app):
    monitor = getattr(app.state, "monitor", None)
    if monitor is None:
        yield
        return
    task = asyncio.create_task(monitor.worker())
    try:
        yield
    finally:
        monitor.stop = True
        monitor.wakeup.set()
        await task


class Monitor:
    def __init__(self, sessions, model):
        self.sessions, self.model = sessions, model
        self.wakeup = asyncio.Event()
        self.stop = self.busy = False
        self.lock = Lock()

    def state(self):
        with self.sessions() as s:
            return {row.key: row.data for row in s.scalars(select(self.model))}

    def save(self, key, data):
        with self.lock, self.sessions() as s:
            s.merge(self.model(key=key, data=data))
            s.commit()

    def scan(self, key, old):
        try:
            data = merge(old, discover(key), int(time()))
        except Exception as exc:
            logging.warning("Notice check failed for %s (%s)", key, type(exc).__name__)
            data = dict(old, attempted=int(time()), failed=True)
        self.save(key, data)

    def run(self, keys, state):
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(lambda k: self.scan(k, state.get(k, {})), keys))

    async def worker(self):
        while not self.stop:
            try:
                await asyncio.wait_for(self.wakeup.wait(), timeout=60)
            except asyncio.TimeoutError:
                pass
            if self.stop:
                break
            requested = self.wakeup.is_set()
            self.wakeup.clear()
            try:
                state = await asyncio.to_thread(self.state)
                if not requested and not state.get("config", {}).get("enabled"):
                    continue
                due = [k for k in INDEXES if time()-state.get(k, {}).get("attempted", 0)
                       >= (900 if requested else INTERVAL)]
                self.busy = True
                await asyncio.to_thread(self.run, due, state)
            except Exception:
                logging.exception("Notice monitor unavailable")
            finally:
                self.busy = False


def mount_watch(app, db, contributor, editor, Bulletin, Store, sources, edition):
    monitor = app.state.monitor = Monitor(app.state.sessions, Store)
    path = "/newsroom/notices/watch"

    @app.get(path)
    def inbox(u=Depends(contributor), s=Depends(db)):
        state = monitor.state()
        known = {canonical(n["url"]) for n in edition}
        known.update(s.scalars(select(Bulletin.source_key).where(Bulletin.source_key.is_not(None))))
        result = []
        for key, index in INDEXES.items():
            current = state.get(key, {})
            result.append(dict(key=key, url=index, office=sources[key]["office"],
                attempted=current.get("attempted"), success=current.get("success"),
                failed=current.get("failed", False),
                alerts=[n for n in current.get("alerts", []) if canonical(n["url"]) not in known],
                latest=[n for n in current.get("latest", []) if canonical(n["url"]) not in known]))
        return dict(enabled=state.get("config", {}).get("enabled", False),
                    busy=monitor.busy or monitor.wakeup.is_set(), sites=result)

    @app.post(path + "/check")
    async def check(u=Depends(contributor)):
        if not monitor.busy:
            monitor.wakeup.set()
        return {"queued": True}

    @app.post(path + "/schedule")
    async def schedule(enabled: bool, u=Depends(editor)):
        await asyncio.to_thread(monitor.save, "config", {"enabled": enabled})
        if enabled:
            monitor.wakeup.set()
        return {"enabled": enabled}
