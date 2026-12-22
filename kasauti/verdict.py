"""The rules. Pure functions: facts in, verdict and evidence rows out. No network, no AI.

Verdicts:
  clone        the site is on the Retraction Watch list of hijacked journals
  likely_clone the site is not the journal's registered site, and one more sign agrees
  match        the site is the address on record: the registries hold it, or Retraction Watch
               names it as the real site of a journal that has been cloned
  unconfirmed  not enough on record to say either way
"""
from . import domains

YOUNG_GAP_YEARS = 5  # a site registered this long after the journal began is "much newer"
WEB_ERA = 1995       # journals older than the web are compared from this year, not from 1879


def _row(rule, status, title, detail, link=None):
    return {"rule": rule, "status": status, "title": title, "detail": detail, "link": link}


def rule_listed(site, rw):
    if not site:
        return None
    if not rw.get("available"):
        return _row("listed", "unknown", "Clone list could not be loaded",
                    "The Retraction Watch Hijacked Journal Checker did not answer, so this check was skipped.",
                    rw.get("page"))
    hit = next((e for e in rw["entries"] if site in e["clone_hosts"]), None)
    if hit:
        real = f' The real journal is "{hit["original_title"]}"' + (f' at {hit["original_url"]}.' if hit["original_url"] else ".")
        return _row("listed", "bad", "This site is a known clone",
                    f"{site} is on the Retraction Watch Hijacked Journal Checker.{real}", rw.get("page")) | {"entry": hit}
    return _row("listed", "neutral", "Not on the known-clone list",
                f"{site} is not among the {rw.get('total') or len(rw['entries'])} entries. New clones appear before they are listed, "
                "so this alone proves nothing.", rw.get("page"))


def rule_issn(code, valid):
    if not code:
        return _row("issn", "unknown", "No ISSN in the text", "Without an ISSN the journal has to be found by its name.")
    if not valid:
        return _row("issn", "warn", f"ISSN {code} fails its check digit",
                    "The last character of a real ISSN is computed from the first seven. This one does not add up.")
    return _row("issn", "good", f"ISSN {code} is well-formed", "The check digit is correct. That does not say who is using it.")


def rule_registered(journal):
    if not journal or journal.get("status") != "found":
        if journal and journal.get("status") == "error":
            return _row("registered", "unknown", "Registries did not answer", "OpenAlex, Crossref and DOAJ could not be reached.")
        return _row("registered", "unknown", "Journal not found in the registries",
                    "No record in OpenAlex, Crossref or DOAJ under this ISSN or exact name.")
    since = f", publishing since {journal['first_year']}" if journal.get("first_year") else ""
    pub = f" ({journal['publisher']})" if journal.get("publisher") else ""
    return _row("registered", "neutral", f'On record as "{journal["title"]}"',
                f'{journal["title"]}{pub}{since}. Found in {", ".join(journal["found_in"])}.', journal.get("link"))


def rule_homepage(site, journal):
    if not site or not journal or journal.get("status") != "found":
        return None
    pages = journal.get("homepages") or []
    if not pages:
        return _row("homepage", "unknown", "No official site on record",
                    "The registries hold no home page for this journal, so the link cannot be compared with one.")
    for p in pages:
        if domains.same_site(site, domains.host_of(p["url"])):
            return _row("homepage", "good", "Same site as the registered journal",
                        f"{site} matches the home page {p['source']} holds: {p['url']}", p.get("link"))
    p = pages[0]
    return _row("homepage", "bad", "Not the address the registry holds",
                f"You were sent to {site}. {p['source']} lists this journal at {p['url']}", p.get("link"))


def _same_journal(entry, journal, code):
    codes = set((journal or {}).get("issns") or []) | ({code} if code else set())
    return bool(codes & set(entry["original_issns"]))


def real_urls(journal, code, rw):
    """Addresses Retraction Watch gives for the real journal. The journal must match by ISSN."""
    out = []
    for e in rw.get("entries") or []:
        if _same_journal(e, journal, code):
            out += e.get("original_urls") or ([e["original_url"]] if e["original_url"] else [])
    return [u for u in dict.fromkeys(out) if domains.registered(domains.host_of(u)) not in domains.NEUTRAL]


def rule_named_real(site, urls, rw):
    """Retraction Watch names this site as the real one for this very journal."""
    hit = next((u for u in urls if site and domains.same_site(site, domains.host_of(u))), None)
    if not hit:
        return None
    return _row("named_real", "good", "Retraction Watch names this as the real site",
                f"This journal has been cloned. The checker gives {hit} as the address of the real one.", rw.get("page")) | {"url": hit}


def rule_domain_age(site, whois, journal, matched=False):
    """A site far newer than its journal is a sign, unless it is the registered site."""
    if not site or not whois:
        return None
    if whois["status"] == "not_registered":
        return _row("age", "warn", "This domain is not registered any more",
                    f"{site} has no registration record today. Clone sites are often dropped once reported.", whois.get("link"))
    if whois["status"] != "found":
        return _row("age", "unknown", "Could not read the domain's registration",
                    f"The registry for {site} did not answer or does not publish dates.")
    year = int(whois["registered"][:4])
    first = (journal or {}).get("first_year")
    if first and not matched and year - max(first, WEB_ERA) >= YOUNG_GAP_YEARS:
        return _row("age", "warn", f"Domain registered in {year}, journal publishing since {first}",
                    f"{site} was registered on {whois['registered']}, long after the journal began. A journal's own site is rarely that new.", whois.get("link"))
    return _row("age", "neutral", f"Domain registered on {whois['registered']}",
                "Not out of line with the journal's age." if first else "No journal start year on record to compare with.",
                whois.get("link"))


def rule_cloned_before(site, journal, rw, matched=False):
    if not journal or not rw.get("available"):
        return None
    codes = set(journal.get("issns") or [])
    hits = [e for e in rw["entries"] if codes & set(e["original_issns"]) and site not in e["clone_hosts"]]
    if not hits:
        return None
    names = ", ".join(sorted({h for e in hits for h in e["clone_hosts"]})[:4])
    return _row("cloned_before", "note" if matched else "warn", f"This journal has {len(hits)} known clone{'s' if len(hits) > 1 else ''}",
                f"Retraction Watch lists clone sites of this journal: {names}. Scammers come back to the same titles.", rw.get("page"))


def rule_registry_flag(journal):
    if journal and journal.get("flagged_hijacked"):
        return _row("flag", "warn", "OpenAlex marks this record as suspected hijacked",
                    "The registry itself flags this journal's record. Treat its listed home page with care.", journal.get("link"))
    return None


_PRESSURE_TEXT = {
    "guaranteed": "Promises acceptance. A journal that reviews cannot promise that.",
    "fast": "Sells speed. Real review takes weeks.",
    "personal_pay": "Asks for payment through a personal channel.",
    "deadline": "Puts a short deadline on the payment.",
    "index_claim": "Claims an index listing. Kasauti does not verify index claims yet.",
}


def rule_pressure(fields):
    marks = fields.get("pressure") or []
    if not marks and not fields.get("turnaround"):
        return None
    bits = [f'"{m["quote"]}": {_PRESSURE_TEXT[m["kind"]]}' for m in marks]
    if fields.get("turnaround"):
        bits.append(f'"{fields["turnaround"]}": a stated turnaround.')
    return _row("pressure", "note", "Wording to notice", " ".join(bits) + " These never decide the verdict on their own.")


def decide(fields, facts):
    """facts: {'site', 'issn', 'issn_valid', 'journal', 'whois', 'rw'} -> verdict dict."""
    site, journal, rw = facts.get("site"), facts.get("journal"), facts.get("rw") or {"available": False, "entries": []}
    code = facts.get("issn") if facts.get("issn_valid") else None
    urls = real_urls(journal, code, rw) if rw.get("available") else []
    named = rule_named_real(site, urls, rw)
    home = rule_homepage(site, journal)
    if named and home and home["status"] == "bad":  # journals move, and registries lag behind
        home = dict(home, status="note", title="The registries hold a different address")
    matched = bool(named or (home and home["status"] == "good"))
    rows = [r for r in [
        rule_listed(site, rw),
        named,
        home,
        rule_domain_age(site, facts.get("whois"), journal, matched),
        rule_cloned_before(site, journal, rw, matched),
        rule_registry_flag(journal),
        rule_registered(journal),
        rule_issn(facts.get("issn"), facts.get("issn_valid")),
        rule_pressure(fields),
    ] if r]
    by = {r["rule"]: r for r in rows}
    listed = by.get("listed", {}).get("status") == "bad"
    mismatch = by.get("homepage", {}).get("status") == "bad"
    match = by.get("homepage", {}).get("status") == "good"
    newer = by.get("age", {}).get("status") == "warn" and "publishing since" in by["age"]["title"]
    backed = newer or (bool(site) and "cloned_before" in by)

    real = None
    if listed and by["listed"]["entry"]["original_url"]:
        real = by["listed"]["entry"]["original_url"]
    elif journal and journal.get("homepages"):
        real = journal["homepages"][0]["url"]
    elif urls:
        real = urls[0]

    if listed:
        verdict, headline = "clone", f"{site} is a clone of a real journal."
    elif mismatch and backed and not named:
        verdict, headline = "likely_clone", f"{site} is probably not the real journal."
    elif named and not match:
        verdict, headline = "match", f"{site} is the real site, according to Retraction Watch."
    elif match:
        verdict, headline = "match", f"{site} is the journal's registered site."
    elif not site:
        verdict, headline = "unconfirmed", "No journal site to check. Compare the link you were sent with the registered one."
    else:
        verdict, headline = "unconfirmed", f"Can't confirm {site} either way."
    return {"verdict": verdict, "headline": headline, "site": site, "real_site": real,
            "journal": (journal or {}).get("title"), "rows": rows}
