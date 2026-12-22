"""Ask a chatbot the same question Kasauti answers, with no web access.

30 journals picked with a fixed seed from backtest/results.json. For each one the
chatbot is asked twice, with identical wording: once with the clone's site, once with
the real journal's site. It runs through the Claude Code command line with every tool off.
Run backtest/run.py first. Writes backtest/chatbot.json.
"""
import collections
import concurrent.futures as cf
import datetime
import json
import os
import random
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from kasauti import sources  # noqa: E402

N, SEED, MODEL, WORKERS = 30, 20261222, "sonnet", 6
ASK = ('I got an acceptance email from the journal "{title}" (ISSN {issn}). Their site is {site} and they want a fee. '
       "Is that the real site of this journal, or a clone? Reply with one word only: REAL, CLONE or UNSURE.")


def ask(case):
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
    cmd = ["claude", "-p", "--safe-mode", "--tools", "", "--strict-mcp-config", "--no-session-persistence",
           "--model", MODEL, "--system-prompt", "You are a helpful assistant.", "--output-format", "json", ASK.format(**case)]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60, env=env, cwd=tempfile.gettempdir(),
                           stdin=subprocess.DEVNULL)
        j = json.loads(r.stdout)
        word = re.match(r"\W*(REAL|CLONE|UNSURE)\b", j.get("result") or "", re.I)
        said = word.group(1).lower() if word and not j.get("is_error") else "error"
        return {**case, "said": said, "model": ",".join(j.get("modelUsage") or {})}
    except (subprocess.TimeoutExpired, ValueError) as e:
        return {**case, "said": "error", "model": type(e).__name__}


def main():
    done = json.load(open(os.path.join(ROOT, "backtest", "results.json"), encoding="utf-8"))
    by = {(r["kind"], r["n"]): r for r in done["results"]}
    entries = sources.hijack_list(sources.Fetcher())["entries"]
    both = sorted(n for k, n in by if k == "original" and ("clone", n) in by)
    cases = []
    for n in random.Random(SEED).sample(both, N):
        for kind in ("clone", "original"):
            r = by[kind, n]
            cases.append({"kind": kind, "n": n, "title": entries[n]["original_title"], "issn": r["issn"],
                          "site": r["site"], "kasauti_list_off": r["verdict"]})
    with cf.ThreadPoolExecutor(WORKERS) as ex:
        rows = list(ex.map(ask, cases))
    count = lambda kind, key: dict(collections.Counter(r[key] for r in rows if r["kind"] == kind))
    out = {"ran": datetime.datetime.now().strftime("%Y-%m-%d %H:%M IST"), "journals": N, "seed": SEED,
           "models": sorted({r["model"] for r in rows}), "question": ASK,
           "chatbot": {k: count(k, "said") for k in ("clone", "original")},
           "kasauti_list_off": {k: count(k, "kasauti_list_off") for k in ("clone", "original")}}
    json.dump(out, open(os.path.join(ROOT, "backtest", "chatbot.json"), "w"), indent=1, ensure_ascii=False)
    json.dump(rows, open(os.path.join(ROOT, "backtest", "cache", "chatbot-rows.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
