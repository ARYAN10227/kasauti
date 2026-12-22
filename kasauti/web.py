"""The two endpoints, as plain functions. server.py and api/*.py are thin wrappers."""
import json
import os
import sys
import time

from . import ai
from . import check as checker
from . import hindi
from . import sources

MAX_BODY = 64_000
RATE_MAX, RATE_WINDOW = 12, 60  # live checks per visitor per minute
_hits = {}


def allow(client, now=None):
    """A best-effort limit kept in this server's memory, never on disk. Each address is forgotten after a minute."""
    now = time.time() if now is None else now
    if len(_hits) > 5000:
        _hits.clear()
    recent = [t for t in _hits.get(client, ()) if now - t < RATE_WINDOW]
    ok = len(recent) < RATE_MAX
    if ok:
        recent.append(now)
    _hits[client] = recent
    return ok
CASES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "cases")


def _load_case(case_id):
    if not case_id.replace("-", "").isalnum():
        return None
    try:
        with open(os.path.join(CASES_DIR, case_id + ".json"), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def _load_backtest(name):
    try:
        with open(os.path.join(os.path.dirname(CASES_DIR), "..", "backtest", name), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def cases():
    """The bundled cases: label and text only. The recordings stay on the server."""
    out = []
    for name in sorted(os.listdir(CASES_DIR)):
        if name.endswith(".json"):
            c = _load_case(name[:-5])
            if c:
                out.append({k: c[k] for k in ("id", "label", "hint", "text", "recorded")})
    return 200, {"cases": out, "backtest": _load_backtest("summary.json"), "chatbot": _load_backtest("chatbot.json")}


def run_check(body, client=None):
    """The endpoint. An unexpected failure becomes a plain message, never a stack trace."""
    try:
        return _run_check(body, client)
    except Exception as e:  # the type only: the message could repeat what a visitor pasted
        print("check failed:", type(e).__name__, file=sys.stderr)
        return 500, {"error": "Something went wrong on our side. Try again in a minute."}


def _in(lang, out):
    """The fixed wording in the visitor's language. The evidence rows stay as the rules wrote them."""
    out["lang"] = lang
    if lang == "hi":
        out["hi"] = {"headline": hindi.headline(out), "advice": hindi.ADVICE[out["advice_id"]]}
    return out


def _run_check(body, client=None):
    """body: {'text': ...} for a live check, or {'case': id} to replay a saved one."""
    if len(body) > MAX_BODY:
        return 413, {"error": "That is too long. Paste just the email, up to about 60,000 characters."}
    try:
        req = json.loads(body or b"{}")
    except (ValueError, RecursionError):  # thousands of nested brackets
        return 400, {"error": "The request was not valid JSON."}
    if not isinstance(req, dict):
        return 400, {"error": "The request was not valid JSON."}
    lang = "hi" if req.get("lang") == "hi" else "en"
    if req.get("case"):
        case = _load_case(str(req["case"]))
        if not case:
            return 404, {"error": "No such sample case."}
        out = checker.check(case["text"], fetcher=sources.Replay(case["recording"]), rw_data=case["rw"])
        out["replayed"] = case["recorded"]
        saved = case.get("explanation_hi" if lang == "hi" else "explanation")
        out["explanation"] = ai.accept_explanation(saved, out["verdict"], ai.facts_for(out), lang)
        out["ai_title"] = None
        return 200, _in(lang, out)
    text = req.get("text")
    if not isinstance(text, str) or not text.strip():
        return 400, {"error": "Paste an email, a link or an ISSN first."}
    if client and not allow(client):  # saved samples above cost nothing, so only live checks count
        return 429, {"error": "Too many checks from your connection. Wait a minute and try again."}
    out = checker.check(text)
    out["ai_title"] = None
    if not out["journal"]:  # the plain rules found no journal, so ask the AI reader for its name
        title = ai.read_title(text)
        if title and title not in out["read"]["titles"]:
            again = checker.check(text, extra_titles=(title,))
            if again["journal"]:
                out = again
                out["ai_title"] = title
    out["explanation"] = ai.explain(out, lang=lang)
    out["replayed"] = None
    return 200, _in(lang, out)
