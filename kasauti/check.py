"""One call: text in, verdict out. Gathers the facts, then hands them to the rules."""
import re
from concurrent.futures import ThreadPoolExecutor

from . import domains, issn, reader, sources, verdict

MAX_TEXT = 20_000

ADVICE = {
    "clone": [
        "Do not pay and do not send your manuscript.",
        "If you already paid, tell your bank today and keep the email.",
        "Submit only through the real journal's site, shown above.",
    ],
    "likely_clone": [
        "Hold the payment until you have checked.",
        "Open the registered site shown above yourself and look for your paper or the same call for papers there.",
        "Write to the editor using the address on the registered site, not the one in this email.",
    ],
    "match": [
        "The link goes to the address on record for this journal.",
        "This says the site is the real one. It does not say the journal is a good one, so still ask your guide.",
    ],
    "unconfirmed": [
        "Kasauti could not find enough on record to decide.",
        "Look the ISSN up on portal.issn.org and compare the address there with the link you were sent.",
        "Ask your guide or librarian before paying anything.",
    ],
    "need_issn": [  # only a link was pasted, and it did not lead to a journal's record
        "A link alone was not enough to find the journal. Add its ISSN, the 8-digit number like 1234-5678, or paste the whole email.",
        "Ask your guide or librarian before paying anything.",
    ],
}

_NOT_NAMES = {"www", "journal", "journals", "home", "index", "html", "php", "issue", "issues", "current", "loi", "toc", "about", "article", "articles"}


def link_names(text):
    """Journal names a bare link may contain: nature.com/nature/ -> ["nature"]. Empty if there is more than a link."""
    bare = re.fullmatch(r"(?:https?://)?([a-z0-9.-]+\.[a-z]{2,})(/[^\s?#]*)?\S*", (text or "").strip(), re.I)
    if not bare:
        return []
    label = domains.registered(bare.group(1)).split(".")[0]
    words = [w for w in (bare.group(2) or "").split("/") if w] + [label[3:] if label.startswith("the") else label]
    out = []
    for w in words:
        w = re.sub(r"[-_]+", " ", w).strip().lower()
        if 3 <= len(w) <= 80 and w not in _NOT_NAMES and re.search(r"[a-z]{3}", w) and w not in out:
            out.append(w)
    return out[:3]


def _journal_behind(f, text, site, pool):
    """A guess from the link itself. It counts only if the registry holds this very site for that journal,
    so a guess can confirm a site but can never accuse one."""
    for r in pool.map(lambda n: sources.openalex_by_title(f, n), link_names(text)):
        if r["status"] == "found" and r.get("homepage") and domains.same_site(site, domains.host_of(r["homepage"])):
            return _merge_journal([r])
    return None


def _merge_journal(records):
    found = [r for r in records if r.get("status") == "found"]
    if not found:
        return {"status": "error" if all(r.get("status") == "error" for r in records) else "not_found"}
    first = lambda key: next((r[key] for r in found if r.get(key)), None)
    years = [r["first_year"] for r in found if r.get("first_year")]
    return {
        "status": "found", "title": first("title"), "publisher": first("publisher"),
        "first_year": min(years) if years else None,
        "homepages": [{"url": r["homepage"], "source": r["source"], "link": r["link"]} for r in found if r.get("homepage")],
        "issns": next((r["issns"] for r in found if r.get("issns")), []),
        "found_in": [r["source"] for r in found], "link": found[0]["link"],
        "flagged_hijacked": any(r.get("flagged_hijacked") for r in found),
    }


def _lookup_issn(f, code, pool):
    jobs = [pool.submit(fn, f, code) for fn in (sources.openalex_by_issn, sources.crossref_by_issn, sources.doaj_by_issn)]
    j = _merge_journal([job.result() for job in jobs])
    if j["status"] == "found" and code not in j["issns"]:
        j["issns"] = j["issns"] + [code]
    return j


def check(text, fetcher=None, use_list=True, extra_titles=(), rw_data=None):
    """Check an email, a link or an ISSN.

    extra_titles come from the AI reader, already validated. rw_data replaces the live
    clone list (the saved demo cases pass the few entries they need).
    """
    f = fetcher or sources.Fetcher()
    fields = reader.read((text or "")[:MAX_TEXT])
    titles = list(extra_titles) + [t for t in fields["titles"] if t not in extra_titles]

    with ThreadPoolExecutor(8) as pool:
        rw_job = pool.submit(sources.hijack_list, f) if use_list and rw_data is None else None
        codes = fields["issns"]
        valid = [c for c in codes if issn.is_valid(c)]
        journal_jobs = [(c, pool.submit(_lookup_issn, f, c, pool)) for c in valid[:2]]

        hosts = fields["hosts"] or fields["mail_hosts"]
        rw = rw_job.result() if rw_job else (rw_data or {"available": False, "entries": []})
        rw = dict(rw, page=sources.RW_PAGE)

        listed = next((e for h in hosts for e in rw["entries"] if h in e["clone_hosts"]), None)
        journal, code = None, (valid[0] if valid else (codes[0] if codes else None))
        for c, job in journal_jobs:
            j = job.result()
            if j["status"] == "found":
                journal, code = j, c
                break
            journal = journal or j
        if (not journal or journal["status"] != "found") and listed and listed["original_issns"]:
            j = _lookup_issn(f, listed["original_issns"][0], pool)
            journal = j if j["status"] == "found" else journal
        if not journal or journal["status"] != "found":
            for t in titles[:3]:
                r = sources.openalex_by_title(f, t)
                if r["status"] == "found":
                    journal = _merge_journal([r])
                    break

        if (not journal or journal["status"] != "found") and hosts and not listed and not codes:
            journal = _journal_behind(f, text, hosts[0], pool) or journal

        pages = [domains.host_of(p["url"]) for p in (journal or {}).get("homepages", [])]
        pages += [domains.host_of(u) for u in verdict.real_urls(journal, code if code and issn.is_valid(code) else None, rw)]
        site = None
        if hosts:
            site = next((h for h in hosts if listed and h in listed["clone_hosts"]), None) \
                or next((h for h in hosts if pages and not any(domains.same_site(h, p) for p in pages)), None) \
                or hosts[0]
        whois = sources.rdap(f, site) if site and not domains.on_shared_host(site) else None

    out = verdict.decide(fields, {
        "site": site, "issn": code, "issn_valid": issn.is_valid(code) if code else False,
        "journal": journal, "whois": whois, "rw": rw,
    })
    found = bool(journal and journal["status"] == "found")
    out["advice_id"] = "need_issn" if out["verdict"] == "unconfirmed" and not found and link_names(text) else out["verdict"]
    out["advice"] = ADVICE[out["advice_id"]]
    out["read"] = {k: fields[k] for k in ("hosts", "issns", "fees", "turnaround")}
    out["read"]["titles"] = titles[:3]
    out["list_updated"] = rw.get("updated")
    return out
