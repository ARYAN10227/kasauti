"""Backtest on the Retraction Watch list, with the list itself switched off.

For every entry we check two things, using only the registry and domain-age rules:
  1. the clone's site with the journal's ISSN  -> should come out clone / likely_clone
  2. the original journal's site with its ISSN -> should NOT come out as a clone

Switching the list off is the point: it shows what Kasauti would say about a
clone nobody has reported yet.

Then the same sites again with the list on ("list_on" in the output):
  1. each clone with its own entries taken out of the list, as if it were not reported yet
  2. each original journal's site with the full list. The list itself names these sites,
     so this only shows the rule does its job. It is not evidence of accuracy.

    python3 backtest/run.py            # writes backtest/results.json and prints the table
"""
import collections
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from kasauti import check, domains, sources  # noqa: E402

CACHE = os.path.join(HERE, "cache")
os.makedirs(CACHE, exist_ok=True)


class Cached(sources.Fetcher):
    """Keeps every answer on disk so a re-run asks each source only once."""

    def get(self, url, binary=False, timeout=None):
        if binary:
            return super().get(url, binary, timeout)
        path = os.path.join(CACHE, hashlib.sha1(url.encode()).hexdigest() + ".json")
        if os.path.exists(path):
            with open(path) as fh:
                return tuple(json.load(fh))
        out = (0, None)
        for attempt in range(3):
            out = super().get(url, timeout=15)
            if out[0] != 0:
                break
            time.sleep(1.5 * (attempt + 1))
        if out[0] != 0:
            with open(path, "w") as fh:
                json.dump(list(out), fh)
        return out


def one(job):
    kind, n, site, code, rw = job
    try:
        r = check.check(f"{site} ISSN {code}" if code else site, fetcher=FETCH, use_list=False, rw_data=rw)
        rows = {row["rule"]: row["status"] for row in r["rows"]}
        return {"kind": kind, "n": n, "site": site, "issn": code, "verdict": r["verdict"], "rows": rows}
    except Exception as e:  # one bad row must not stop the run
        return {"kind": kind, "n": n, "site": site, "issn": code, "verdict": "error", "rows": {}, "error": repr(e)[:200]}


def unreported(rw, host):
    """The list as it was before anyone reported this clone."""
    return dict(rw, entries=[e for e in rw["entries"] if host not in e["clone_hosts"]])


def count(results):
    out = {}
    for kind in ("clone", "original"):
        out[kind] = dict(collections.Counter(r["verdict"] for r in results if r["kind"] == kind))
        out[kind]["total"] = sum(1 for r in results if r["kind"] == kind)
    return out


FETCH = Cached()

if __name__ == "__main__":
    rw = sources.hijack_list(sources.Fetcher())
    jobs = []
    for n, e in enumerate(rw["entries"]):
        code = (e["original_issns"] or e["clone_issns"] or [""])[0]
        for host in e["clone_hosts"][:1]:
            jobs.append(("clone", n, host, code, None))
        if e["original_url"]:
            host = domains.registered(domains.host_of(e["original_url"]))
            if host and host not in e["clone_hosts"]:
                jobs.append(("original", n, e["original_url"], code, None))
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(one, jobs))
        on = list(pool.map(one, [(k, n, s, c, unreported(rw, s) if k == "clone" else rw) for k, n, s, c, _ in jobs]))
    summary, list_on = count(results), count(on)
    out = {"list_updated": rw.get("updated"), "entries": len(rw["entries"]), "ran": time.strftime("%Y-%m-%d %H:%M %Z"),
           "summary": summary, "list_on": list_on, "results": results, "results_list_on": on}
    with open(os.path.join(HERE, "results.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    # results.json repeats the list's sites row by row, so it stays out of the repo. The counts go in.
    with open(os.path.join(HERE, "summary.json"), "w") as fh:
        json.dump({k: out[k] for k in ("ran", "list_updated", "entries", "summary", "list_on")}, fh, indent=1)
    print(json.dumps({"list_off": summary, "list_on": list_on}, indent=1))
