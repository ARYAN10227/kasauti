"""Record one demo case: run a live check and save every answer it got.

    python3 backtest/record_case.py <id> <label> <hint> <text-file>

The saved file holds the registry answers and only the clone-list entries this
case touches, so the demo replays the same way with every source offline.
"""
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kasauti import check, sources  # noqa: E402

case_id, label, hint, path = sys.argv[1:5]
text = open(path, encoding="utf-8").read().strip()
record = {}
fetcher = sources.Fetcher(record=record)
rw = sources.hijack_list(fetcher)
first = check.check(text, fetcher=fetcher)
codes = set(first["read"]["issns"])
hosts = set(first["read"]["hosts"])
keep = [e for e in rw["entries"] if hosts & set(e["clone_hosts"]) or codes & set(e["original_issns"])
        or (first.get("journal") and e["original_title"] == first["journal"])]
slim = {"available": rw["available"], "updated": rw.get("updated"), "entries": keep, "total": len(rw["entries"])}
case = {"id": case_id, "label": label, "hint": hint, "text": text,
        "recorded": datetime.date.today().isoformat(), "rw": slim, "recording": record}
replayed = check.check(text, fetcher=sources.Replay(record), rw_data=slim)
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "cases", case_id + ".json")
with open(out, "w", encoding="utf-8") as fh:
    json.dump(case, fh, ensure_ascii=False, indent=1)
print(case_id, "live:", first["verdict"], "| replay:", replayed["verdict"], "|", len(record), "answers saved")
