import re
from urllib.request import Request,HTTPRedirectHandler,build_opener
from urllib.parse import quote,urljoin,urlsplit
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


