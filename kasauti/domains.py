"""Host names: pull them out of URLs and reduce them to the registered domain. No network."""
import re
from urllib.parse import urlparse

# Two-part public suffixes that show up in journal addresses. This is a short
# hand-kept list, not the full Public Suffix List; see "Known limits" in the README.
_TWO_PART = {
    "co.uk", "ac.uk", "org.uk", "co.in", "ac.in", "org.in", "net.in", "edu.in", "res.in",
    "gov.in", "nic.in", "co.nz", "ac.nz", "org.nz", "com.au", "edu.au", "org.au",
    "com.br", "org.br", "com.cn", "edu.cn", "ac.cn", "org.cn", "net.cn", "co.za", "ac.za",
    "org.za", "com.tr", "edu.tr", "org.tr", "com.pk", "edu.pk", "org.pk", "ac.ir", "co.ir",
    "co.id", "ac.id", "or.id", "com.my", "edu.my", "com.sg", "edu.sg", "co.jp", "ac.jp",
    "or.jp", "co.kr", "ac.kr", "or.kr", "com.mx", "org.mx", "com.ar", "org.ar", "com.ua",
    "org.ua", "com.pl", "edu.pl", "com.ng", "edu.ng", "com.bd", "ac.bd", "edu.bd", "com.eg",
    "edu.eg", "com.sa", "edu.sa", "com.co", "edu.co", "com.pe", "edu.pe", "ac.th", "co.th",
    "com.vn", "edu.vn", "com.ph", "edu.ph", "com.hk", "edu.hk", "com.tw", "edu.tw",
    "ac.rs", "edu.rs", "co.il", "ac.il", "com.es", "com.pt", "com.ro", "com.gr",
}

# Publishers that serve one journal from more than one of their own domains.
_FAMILIES = [
    {"elsevier.com", "sciencedirect.com", "cell.com", "thelancet.com"},
    {"springer.com", "springernature.com", "nature.com", "biomedcentral.com", "springeropen.com"},
    {"wiley.com", "onlinelibrary.wiley.com"},
    {"tandfonline.com", "taylorandfrancis.com", "taylorfrancis.com"},
    {"sagepub.com", "sagepub.in"},
    {"oup.com", "oxfordjournals.org"},
    {"ieee.org", "computer.org"},
    {"degruyter.com", "degruyterbrill.com", "brill.com"},
]

# Hosts that appear in journal emails but are never the journal's own site.
NEUTRAL = {
    "gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "rediffmail.com", "google.com",
    "doi.org", "orcid.org", "scopus.com", "clarivate.com", "webofscience.com", "whatsapp.com",
    "wa.me", "facebook.com", "twitter.com", "x.com", "linkedin.com", "youtube.com",
    "youtu.be", "paypal.com", "razorpay.com", "paytm.com", "instamojo.com", "ugc.ac.in",
    "ugc.gov.in", "crossref.org", "issn.org", "doaj.org", "bit.ly", "t.me", "telegram.org",
    "publons.com", "researchgate.net", "googleusercontent.com", "goo.gl",
}

# Hosts are found by cutting the text into tokens first and checking each token whole.
# Scanning with one nested pattern was quadratic on input like "a.a.a.a..." (2 s on 20 kB).
_TOKEN = re.compile(r"[A-Za-z0-9@._%+:/~?=&#-]{4,300}")
_HOST = re.compile(r"(?i)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.){1,8}[a-z]{2,24}")
_TLD_OK = re.compile(r"(?i)\.(com|org|net|info|in|eu|uk|us|co|io|site|online|xyz|press|pub|science|"
                     r"edu|ac|asia|biz|me|cn|ru|ir|pk|tr|br|fr|de|es|it|nl|pl|id|my|nz|au|za|jp|kr|"
                     r"media|world|top|link|live|tech|space|website|academy|education|cat|ch|se|at|be)$")


def host_of(url):
    """Lower-case host of a URL-ish string, or '' if there is none."""
    u = (url or "").strip()
    if not u:
        return ""
    if "://" not in u:
        u = "http://" + u
    try:
        host = urlparse(u).hostname or ""
    except ValueError:
        return ""
    return host.lower().rstrip(".")


def registered(host):
    """'www.journals.elsevier.com' -> 'elsevier.com'; 'x.ac.in' -> 'x.ac.in'."""
    host = (host or "").lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    parts = host.split(".")
    if len(parts) <= 2:
        return host
    if ".".join(parts[-2:]) in _TWO_PART:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def same_site(a, b):
    """True when two hosts belong to the same registered domain or publisher family."""
    ra, rb = registered(a), registered(b)
    if not ra or not rb:
        return False
    if ra == rb:
        return True
    return any(ra in fam and rb in fam for fam in _FAMILIES)


def find_hosts(text):
    """Hosts linked or named in the text, and hosts that only appear in email addresses.

    Returns (linked, mail_only). Both are lists of registered domains, in order.
    """
    linked, mail = [], []
    for token in _TOKEN.findall(text or ""):
        token = token.strip(".,;:?&#=-")
        if "@" in token:
            host = token.rsplit("@", 1)[1].split("/")[0]
            if _HOST.fullmatch(host):
                mail.append(registered(host))
            continue
        explicit = token.lower().startswith(("http://", "https://", "www."))
        host = re.sub(r"(?i)^https?://", "", token).split("/")[0].split("?")[0].split(":")[0].split("#")[0]
        if _HOST.fullmatch(host) and (explicit or _TLD_OK.search(host)):
            linked.append(registered(host))
    linked = list(dict.fromkeys(linked))
    mail = [h for h in dict.fromkeys(mail) if h not in linked]
    return linked, mail
