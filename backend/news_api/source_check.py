"""Two fixed public notice indexes. No user-supplied network destinations."""
import base64
import re
from threading import Lock
from time import monotonic, sleep
from urllib.parse import quote, urljoin, urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener
from urllib.robotparser import RobotFileParser

from bs4 import BeautifulSoup
from fastapi import HTTPException

DISTRICT = "argha-passport"
CITY = "ktm-assembly-20"
SITES = {
    DISTRICT: ("https://daoarghakhanchi.moha.gov.np/page/notice", "/post/", "table a[href]"),
    CITY: ("https://kathmandu.gov.np/np/contents/notices", "/np/notices/", "section a[href]"),
}
AGENT = "ArkoUpdate"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url, limit):
    req = Request(url, headers={"User-Agent": AGENT + "/0.4 (public notice check)"})
    with build_opener(NoRedirect).open(req, timeout=10) as res:
        data = res.read(limit + 1)
        if len(data) > limit or res.status != 200:
            raise ValueError("Unexpected response")
        return data


def allowed_link(index, href, prefix):
    url = urljoin(index, href)
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.netloc != urlsplit(index).netloc
            or not parsed.path.startswith(prefix) or parsed.query or parsed.fragment
            or not re.fullmatch(r"[\w\u0900-\u097f./-]+", parsed.path) or ".." in parsed.path):
        return None
    return quote(url, safe=":/")


def parse_listing(source, data):
    index, prefix, selector = SITES[source]
    page = BeautifulSoup(data.decode("utf8"), "html.parser")
    found = {}
    for a in page.select(selector):
        label = a.select_one("h6" if source == DISTRICT else "h3")
        link = allowed_link(index, a["href"], prefix)
        if link and label and label.get_text(strip=True):
            found[link] = {"url": link, "title": label.get_text(" ", strip=True)[:240],
                           "context": " ".join(a.parent.parent.stripped_strings)[:360],
                           "readable": source == DISTRICT}
    if not found:
        raise ValueError("No listing")
    return list(found.values())[:20]


class SourceCheck:
    def __init__(self):
        self.cache = {}
        self.lock = Lock()
        self.last = {}

    def get(self, source, url, limit):
        index = SITES[source][0]
        robots = urljoin(index, "/robots.txt")
        if robots not in self.cache or monotonic() - self.cache[robots][0] > 3600:
            policy = RobotFileParser()
            policy.parse(fetch(robots, 128000).decode("utf8").splitlines())
            self.cache[robots] = monotonic(), policy
        policy = self.cache[robots][1]
        if not policy.can_fetch(AGENT, url) or policy.crawl_delay(AGENT) or policy.request_rate(AGENT):
            raise HTTPException(403, "Automated reading unavailable. Use the official page.")
        sleep(max(0, 2 - (monotonic() - self.last.get(source, -100))))
        self.last[source] = monotonic()
        return fetch(url, limit)

    def check(self, source, link, extract):
        if source not in SITES:
            raise HTTPException(422, "This office requires manual import.")
        if not self.lock.acquire(blocking=False):
            raise HTTPException(429, "Another check is in progress.")
        try:
            index = SITES[source][0]
            if source not in self.cache or monotonic() - self.cache[source][0] >= 900:
                items = parse_listing(source, self.get(source, index, 2500000))
                self.cache[source] = monotonic(), items
            items = self.cache[source][1]
            if not link:
                return items
            row = next((n for n in items if n["url"] == link and n["readable"]), None)
            if not row:
                raise HTTPException(422, "Choose a current district listing.")
            if link in self.cache and monotonic() - self.cache[link][0] < 900:
                return self.cache[link][1]
            page = BeautifulSoup(self.get(source, row["url"], 2000000).decode("utf8"), "html.parser")
            images = page.select(".page_content img[src]")
            if len(images) != 1:
                raise ValueError()
            image = allowed_link(index, images[0]["src"], "/images/cache/")
            if not image or not image.lower().endswith((".jpg", ".jpeg", ".png")):
                raise ValueError()
            # One same-host scan only. Rate limits and robots policy apply to it too.
            data = self.get(source, image, 5242880)
            if not data.startswith((b"\xff\xd8", b"\x89PNG")):
                raise ValueError()
            body = extract(base64.b64encode(data))
            if not 10 <= len(body.strip()) <= 20000:
                raise ValueError()
            date = page.select_one(".page_content .hstack .ms-auto")
            result = {**row, "body": body, "dateLabel": date.get_text(strip=True) if date else ""}
            if len(self.cache) >= 32:
                self.cache = {k:v for k,v in self.cache.items() if k in SITES or k.endswith("/robots.txt")}
            self.cache[link] = monotonic(), result
            return result
        except (OSError, ValueError, UnicodeError):
            raise HTTPException(502, "Could not read this source reliably. Open the original and import manually.")
        finally:
            self.lock.release()
