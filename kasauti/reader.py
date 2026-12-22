"""Read an email, a link or an ISSN into fields, with plain rules. No network, no AI.

This is the reader that always runs. An AI reader may add a journal title, but
only if that title is literally in the text (see ai.py).
"""
import re

from . import domains, issn

_CAP = r"[A-Z\u00C0-\u00DE][\w'&-]*"
_JOIN = r"(?:of|the|and|for|in|on|de|des|du|la|le|del|der|und|et|y|e|&)"
# A capitalised word, then up to nine more words that are capitalised or short joiners.
_TITLE = re.compile(rf"\b({_CAP}(?: (?:{_CAP}|{_JOIN}\b)){{0,9}})")
_STOP = re.compile(r"(?i)\s+(?:ISSN|E-?ISSN|P-?ISSN|Vol(?:ume)?|Issue|Dear|Regards|Kindly|Please|Submit)\b.*$")
_TITLE_WORD = re.compile(r"(?i)\b(journal|review|reviews|annals|bulletin|transactions|letters|studies|"
                         r"reports?|proceedings|archives|acta|revista|quarterly|research)\b")
_MONEY = re.compile(r"(?i)(₹|rs\.?|inr|usd|us\$|\$|€|eur)\s?([\d][\d,]*(?:\.\d+)?)|([\d][\d,]*(?:\.\d+)?)\s?(inr|usd|rupees|dollars|euros?)")
_DAYS = re.compile(r"(?i)\b(?:within|in)\s+(\d{1,3})\s*(?:-\s*\d{1,3}\s*)?(hours?|hrs?|days?|working days|weeks?)\b")

_PRESSURE = [
    ("guaranteed", re.compile(r"(?i)\b(guaranteed?|assured|100\s?%)\s+(acceptance|publication)\b")),
    ("fast", re.compile(r"(?i)\b(fast[- ]track|rapid publication|quick publication|express publication)\b")),
    ("personal_pay", re.compile(r"(?i)\b(upi|g\s?pay|google pay|phone\s?pe|paytm|western union|personal account|whatsapp)\b")),
    ("deadline", re.compile(r"(?i)\b(pay|payment|fee|charges?)\b[^\n]{0,80}?\b(today|tomorrow|before|immediately|last date|at the earliest)\b(?: \w+)?")),
    ("index_claim", re.compile(r"(?i)\b(scopus|web of science|sci[- ]?e?\b|ugc[- ]?care|pubmed)\b")),
]


def _titles(text):
    found = []
    for m in _TITLE.finditer(text):
        t = _STOP.sub("", m.group(1))
        t = re.sub(r"^(?:The|In|On|For|Of|And)\s+", "", t)
        t = re.sub(rf"(?:\s+{_JOIN})+$", "", t)
        if len(t.split()) >= 2 and _TITLE_WORD.search(t) and len(t) <= 120 and t not in found:
            found.append(t)
    # Longer names first: "Journal" alone inside a longer match is noise.
    return sorted(found, key=lambda t: (-len(t.split()), text.find(t)))[:5]


def read(text):
    """Return the fields the checks need. Everything returned is a substring of the text."""
    text = (text or "").strip()
    linked, mail_only = domains.find_hosts(text)
    issns = issn.find_all(text)
    fees = []
    for m in _MONEY.finditer(text):
        s = m.group(0).strip()
        if s not in fees:
            fees.append(s)
    days = _DAYS.search(text)
    pressure = [{"kind": kind, "quote": m.group(0).strip()}
                for kind, rx in _PRESSURE for m in [rx.search(text)] if m]
    return {
        "hosts": [h for h in linked if h not in domains.NEUTRAL],
        "mail_hosts": [h for h in mail_only if h not in domains.NEUTRAL],
        "issns": issns,
        "titles": _titles(text),
        "fees": fees[:3],
        "turnaround": days.group(0) if days else None,
        "pressure": pressure,
        "is_email": len(text.split()) > 12,
    }
