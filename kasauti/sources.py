"""Everything that touches the network. Each call returns plain dicts.

A Fetcher can record what it fetched, and a Replay answers from a recording.
The three bundled demo cases run on Replay, so they never depend on a live site.
"""
import html
import io
import json
import os
import re
import ssl
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zipfile

from . import domains, issn

UA = "kasauti/0.1 (journal clone checker; hackathon project)"
RW_SHEET = "https://docs.google.com/spreadsheets/d/1ak985WGOgGbJRJbZFanoktAN_UFeExpE"
RW_PAGE = "https://retractionwatch.com/the-retraction-watch-hijacked-journal-checker/"
MAX_BYTES = 3_000_000


def _ssl_context():
    ctx = ssl.create_default_context()
    # python.org builds on macOS ship without a CA bundle; the system one is here.
    if not ctx.get_ca_certs() and os.path.exists("/etc/ssl/cert.pem"):
        ctx = ssl.create_default_context(cafile="/etc/ssl/cert.pem")
    return ctx


class Fetcher:
    """Live HTTP GET with a size cap. status is 200, 404 or 0 (could not reach)."""

    def __init__(self, timeout=8, record=None):
        self.timeout = timeout
        self.record = record
        self._ctx = _ssl_context()

    def get(self, url, binary=False, timeout=None):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json, */*"})
            with urllib.request.urlopen(req, timeout=timeout or self.timeout, context=self._ctx) as r:
                raw = r.read(MAX_BYTES + 1)
                if len(raw) > MAX_BYTES:
                    out = (0, None)
                elif binary:
                    return 200, raw
                else:
                    out = (200, json.loads(raw.decode("utf-8", "replace")))
        except urllib.error.HTTPError as e:
            out = (404 if e.code == 404 else 0, None)
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            out = (0, None)
        if self.record is not None and not binary:
            self.record[url] = list(out)
        return out


class Replay:
    """Answers from a saved recording; anything not recorded counts as unreachable."""

    def __init__(self, recording):
        self.recording = recording

    def get(self, url, binary=False, timeout=None):
        hit = self.recording.get(url)
        return (hit[0], hit[1]) if hit else (0, None)


# ---- journal registries -------------------------------------------------

def openalex_by_issn(f, code):
    url = "https://api.openalex.org/sources/issn:" + code
    status, j = f.get(url)
    return _openalex(j, status, "https://openalex.org/sources?filter=issn:" + code)


def openalex_by_title(f, title):
    url = "https://api.openalex.org/sources?per-page=5&search=" + urllib.parse.quote(title)
    status, j = f.get(url)
    want = _norm_title(title)
    if not want:
        return {"status": "not_found"}
    for res in (j or {}).get("results", []):
        names = [res.get("display_name") or ""] + (res.get("alternate_titles") or [])
        if any(_norm_title(n) == want for n in names):
            return _openalex(res, 200, res.get("id") or url)
    return {"status": "error" if status == 0 else "not_found"}


def _norm_title(t):
    """Compare titles without case, accents or punctuation. Other scripts are kept."""
    t = "".join(c for c in unicodedata.normalize("NFKD", t or "") if not unicodedata.combining(c))
    return re.sub(r"[\W_]+", " ", t.lower()).strip().removeprefix("the ")


def _openalex(j, status, link):
    if status != 200 or not j:
        return {"status": "error" if status == 0 else "not_found"}
    return {
        "status": "found", "source": "OpenAlex", "link": link,
        "title": j.get("display_name"), "publisher": j.get("host_organization_name"),
        "first_year": j.get("first_publication_year"), "homepage": j.get("homepage_url"),
        "issns": j.get("issn") or [], "works": j.get("works_count"),
        "flagged_hijacked": bool(j.get("is_suspected_hijacked")),
    }


def doaj_by_issn(f, code):
    status, j = f.get("https://doaj.org/api/search/journals/issn:" + code)
    if status != 200:
        return {"status": "error" if status == 0 else "not_found"}
    results = (j or {}).get("results") or []
    if not results:
        return {"status": "not_found"}
    b = results[0].get("bibjson", {})
    return {
        "status": "found", "source": "DOAJ", "link": "https://doaj.org/toc/" + code,
        "title": b.get("title"), "publisher": (b.get("publisher") or {}).get("name"),
        "homepage": (b.get("ref") or {}).get("journal"),
    }


def _first_year(years):
    """Earliest year on record. A lone 1970 followed by a long gap is a blank date, not a year."""
    years = sorted(set(years))
    if len(years) > 1 and years[0] == 1970 and years[1] - 1970 > 5:
        years = years[1:]
    return years[0] if years else None


def crossref_by_issn(f, code):
    status, j = f.get("https://api.crossref.org/journals/" + code)
    if status != 200 or not j:
        return {"status": "error" if status == 0 else "not_found"}
    m = j.get("message", {})
    years = [y for y, n in (m.get("breakdowns", {}).get("dois-by-issued-year") or []) if n]
    return {
        "status": "found", "source": "Crossref",
        "link": "https://search.crossref.org/search/works?q=" + code,
        "title": m.get("title"), "publisher": m.get("publisher"),
        "first_year": _first_year(years),
    }


# ---- domain registration ------------------------------------------------

_RDAP_DIRECT = {
    "com": "https://rdap.verisign.com/com/v1/domain/",
    "net": "https://rdap.verisign.com/net/v1/domain/",
    "org": "https://rdap.publicinterestregistry.org/rdap/domain/",
}


RDAP_LIST = "https://data.iana.org/rdap/dns.json"
_rdap_tlds = set()


def _publishes_dates(f, tld):
    """Does this ending's registry answer date lookups at all? Many countries' registries (.de, .ir) don't."""
    if tld in _RDAP_DIRECT:
        return True
    if not _rdap_tlds:
        status, j = f.get(RDAP_LIST)
        if status == 200 and j:
            _rdap_tlds.update(t.lower() for s in j.get("services", []) for t in s[0])
    return tld in _rdap_tlds


def rdap(f, domain):
    """When was this domain registered? status: found, not_registered or error."""
    tld = domain.rsplit(".", 1)[-1]
    urls = [_RDAP_DIRECT[tld] + domain] if tld in _RDAP_DIRECT else []
    urls.append("https://rdap.org/domain/" + domain)
    last = 0
    for url in urls:
        status, j = f.get(url)
        last = status or last
        if status == 200 and j:
            reg = next((e.get("eventDate", "")[:10] for e in j.get("events", [])
                        if e.get("eventAction") == "registration"), None)
            if reg:
                return {"status": "found", "registered": reg, "link": url}
        if status == 404:  # "no such domain", or only "no such registry": the second proves nothing
            return {"status": "not_registered", "link": url} if _publishes_dates(f, tld) else {"status": "error"}
    return {"status": "error"}


# ---- Retraction Watch Hijacked Journal Checker ---------------------------

def parse_rw_xlsx(raw):
    """The checker is published as a spreadsheet. Read it with the standard library."""
    z = zipfile.ZipFile(io.BytesIO(raw))
    shared = z.read("xl/sharedStrings.xml").decode("utf-8", "replace")
    strings = [html.unescape("".join(re.findall(r"<t[^>]*>([^<]*)</t>", si)))
               for si in re.findall(r"<si>(.*?)</si>", shared, re.S)]
    sheet = z.read("xl/worksheets/sheet1.xml").decode("utf-8", "replace")
    updated, entries = None, []
    for row in re.findall(r"<row [^>]*>(.*?)</row>", sheet, re.S):
        cells = {}
        for attrs, body in re.findall(r"<c ([^>]*?)(?:/>|>(.*?)</c>)", row, re.S):
            col = re.search(r'r="([A-Z]+)', attrs)
            val = re.search(r"<v>([^<]*)</v>", body or "")
            if not col or not val:
                continue
            v = val.group(1)
            if 't="s"' in attrs:
                v = strings[int(v)] if v.isdigit() and int(v) < len(strings) else ""
            cells[col.group(1)] = v.strip()
        m = re.search(r"last updated ([A-Z][a-z]+ \d{1,2}, \d{4})", " ".join(cells.values()))
        if m:
            updated = m.group(1)
        if not re.fullmatch(r"\d+(\.0)?", cells.get("A", "")):
            continue
        # Some cells hold two addresses or a note such as "ceased publication".
        urls = re.findall(r"https?://[^\s,;]+", cells.get("G", ""))
        hosts = [domains.registered(domains.host_of(u)) for u in re.split(r"[\s,;]+", cells.get("C", "")) if "." in u]
        entries.append({
            "clone_title": cells.get("B", ""), "clone_hosts": [h for h in hosts if h],
            "clone_issns": issn.find_all(cells.get("D", "")),
            "original_title": cells.get("E", ""), "original_issns": issn.find_all(cells.get("F", "")),
            "original_url": urls[0] if urls else "", "original_urls": urls,
        })
    return {"updated": updated, "entries": entries}


_rw_cache = {"at": 0, "data": None}


def hijack_list(f, cache_path=None, max_age=86400):
    """Fetch the checker from Retraction Watch's own public sheet. We keep no copy in the repo."""
    now = time.time()
    if _rw_cache["data"] and now - _rw_cache["at"] < max_age:
        return _rw_cache["data"]
    cache_path = cache_path or os.path.join(os.environ.get("TMPDIR", "/tmp"), "kasauti-rw.json")
    try:
        if now - os.path.getmtime(cache_path) < max_age:
            with open(cache_path) as fh:
                data = json.load(fh)
            _rw_cache.update(at=now, data=data)
            return data
    except (OSError, ValueError):
        pass
    status, raw = f.get(RW_SHEET + "/export?format=xlsx", binary=True, timeout=20)
    if status != 200 or not raw:
        return {"available": False, "entries": []}
    try:
        data = parse_rw_xlsx(raw)
    except (zipfile.BadZipFile, KeyError, ValueError):
        return {"available": False, "entries": []}
    data["available"] = bool(data["entries"])
    if data["available"]:
        _rw_cache.update(at=now, data=data)
        try:
            with open(cache_path, "w") as fh:
                json.dump(data, fh)
        except OSError:
            pass
    return data
