(function () {
  "use strict";
  var LABELS = { clone: "Clone", likely_clone: "Probably a clone", match: "Matches the record", unconfirmed: "Can't confirm" };
  var MARK = { bad: "✕", warn: "!", good: "✓", neutral: "·", unknown: "?", note: "i" };
  var $ = function (id) { return document.getElementById(id); };
  var LABELS_HI = { clone: "क्लोन", likely_clone: "शायद क्लोन", match: "रिकॉर्ड से मेल खाती है", unconfirmed: "पक्का नहीं कह सकते" };
  var SAID = { en: "Worded by AI from the evidence below, then checked by code. The verdict comes from the rules.", hi: "AI ने नीचे दिए सबूतों से लिखा, फिर कोड ने जाँचा। फ़ैसला नियमों का है।" };
  var HI = {
    "Paste an email, a link or an ISSN first.": "पहले ईमेल, लिंक या ISSN पेस्ट कीजिए।",
    "That is too long. Paste just the email.": "यह बहुत लंबा है। सिर्फ़ ईमेल पेस्ट कीजिए।",
    "Too many checks from your connection. Wait a minute and try again.": "आपके कनेक्शन से बहुत ज़्यादा जाँच हुई हैं। एक मिनट रुककर फिर कोशिश कीजिए।",
    "Something went wrong on our side. Try again in a minute.": "हमारी तरफ़ से कोई गड़बड़ी हुई। एक मिनट बाद फिर कोशिश कीजिए।",
    "Could not reach Kasauti. Check your connection and try again.": "Kasauti से संपर्क नहीं हो पाया। अपना इंटरनेट देखकर फिर कोशिश कीजिए।",
    "The registries are taking too long. Try again in a minute.": "रजिस्ट्रियों से जवाब आने में बहुत देर हो रही है। एक मिनट बाद फिर कोशिश कीजिए।",
    "Replaying the saved answers…": "सहेजे हुए जवाब दिखाए जा रहे हैं…",
    "Asking the registries… this takes a few seconds.": "रजिस्ट्रियों से पूछा जा रहा है… कुछ सेकंड लगेंगे।"
  };
  var seen = {};  // answers already on this page, so switching language back does not ask again
  var say = function (s) { return lang === "hi" && HI[s] || s; };
  var chosenCase = null, lang = "en", last = null;

  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function safeLink(url, text) {
    if (!/^https?:\/\//i.test(url || "")) return document.createTextNode(text || url || "");
    var a = el("a", null, text || url); a.href = url; a.rel = "noopener noreferrer nofollow"; a.target = "_blank"; return a;
  }

  function show(r) {
    $("error").hidden = true;
    $("verdict").className = "verdict v-" + r.verdict;
    var hi = r.lang === "hi" && r.hi;
    $("verdict").lang = hi ? "hi" : "en"; $("advice").lang = hi ? "hi" : "en";
    $("v-label").textContent = (hi ? LABELS_HI : LABELS)[r.verdict] || r.verdict;
    $("v-headline").textContent = hi ? r.hi.headline : r.headline;
    $("said-hint").textContent = SAID[hi ? "hi" : "en"]; $("ev-note").hidden = !hi;
    $("adv-h").textContent = hi ? "अब क्या करें" : "What to do now";
    var real = $("v-real"); real.textContent = ""; real.hidden = !r.real_site || r.verdict === "match";
    if (!real.hidden) { real.appendChild(document.createTextNode(hi ? (r.journal ? r.journal + " की दर्ज साइट: " : "दर्ज साइट: ") : (r.journal ? r.journal + " is registered at " : "Registered site: "))); real.appendChild(safeLink(r.real_site)); }
    $("v-said").hidden = !r.explanation; $("v-said-text").textContent = r.explanation || "";
    $("no-ai").hidden = !!r.explanation;
    $("no-ai").textContent = hi ? "AI की व्याख्या अभी उपलब्ध नहीं है। फ़ैसला और सबूत उसके बिना भी पूरे हैं।" : "The AI explanation isn't available right now. The answer and the evidence don't depend on it.";
    var ev = $("evidence"); ev.textContent = "";
    r.rows.forEach(function (row) {
      var li = el("li"); li.appendChild(el("span", "dot s-" + row.status, MARK[row.status] || "·"));
      var body = el("div"); body.appendChild(el("div", "ev-title", row.title)); body.appendChild(el("div", "ev-detail", row.detail));
      if (row.link && /^https?:/i.test(row.link)) { var s = el("div", "ev-src"); s.appendChild(safeLink(row.link, "See the source")); body.appendChild(s); }
      li.appendChild(body); ev.appendChild(li);
    });
    var adv = $("advice"); adv.textContent = ""; (hi ? r.hi.advice : r.advice || []).forEach(function (a) { adv.appendChild(el("li", null, a)); });
    var bits = [];
    if (r.read.hosts.length) bits.push("site " + r.read.hosts.join(", "));
    if (r.read.issns.length) bits.push("ISSN " + r.read.issns.join(", "));
    if (r.read.titles && r.read.titles.length) bits.push("name \u201c" + r.read.titles[0] + "\u201d");
    if (r.ai_title) bits.push("the name was found by AI and checked against your text");
    if (r.read.fees.length) bits.push("fee " + r.read.fees.join(", "));
    $("read").textContent = (bits.length ? "Read from your text: " + bits.join(" · ") + ". " : "Kasauti found no site, ISSN or journal name in that text. ") +
      (r.replayed ? "This is a sample email we wrote. The registry answers were saved on " + r.replayed + ", so it replays the same way every time." :
        (r.list_updated ? "Clone list last updated " + r.list_updated + "." : ""));
    $("result").hidden = false;
    $("result").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function fail(msg) { $("result").hidden = true; var e = $("error"); e.textContent = say(msg); e.lang = lang; e.hidden = false; }

  function run(payload) {
    last = payload; payload = Object.assign({ lang: lang }, payload);
    var key = JSON.stringify(payload);
    if (seen[key]) { show(seen[key]); return; }
    var go = $("go"); go.disabled = true;
    $("status").textContent = ""; $("status").appendChild(el("span", "spinner")); $("status").appendChild(document.createTextNode(say(payload.case ? "Replaying the saved answers…" : "Asking the registries… this takes a few seconds.")));
    var stop = new AbortController(), timer = setTimeout(function () { stop.abort(); }, 35000);
    fetch("/api/check", { signal: stop.signal, method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) })
      .then(function (res) {
        // The firewall in front refuses a flood of checks with a page that is not JSON.
        if (res.status === 403 || res.status === 429) return res.json().catch(function () { return {}; }).then(function (j) { return { ok: false, j: { error: j.error || "Too many checks from your connection. Wait a minute and try again." } }; });
        return res.json().then(function (j) { return { ok: res.ok, j: j }; });
      })
      .then(function (x) { if (!x.ok) { fail(x.j.error || "Something went wrong. Try again."); } else { if (x.j.explanation) seen[key] = x.j; show(x.j); } })
      .catch(function () { fail(stop.signal.aborted ? "The registries are taking too long. Try again in a minute." : "Could not reach Kasauti. Check your connection and try again."); })
      .then(function () { clearTimeout(timer); go.disabled = false; $("status").textContent = ""; });
  }

  function table(rows) {
    var wrap = el("div", "scroll"), t = el("table");
    rows.forEach(function (r, i) { var tr = el("tr"); r.forEach(function (x, k) { tr.appendChild(el(i === 0 || k === 0 ? "th" : "td", k ? "num" : null, x)); }); t.appendChild(tr); });
    wrap.appendChild(t); return wrap;
  }

  function chatbot(b) {
    var body = $("cb-body"), n = b.journals, of = function (x) { return (x || 0) + " of " + n; };
    var a = b.chatbot, k = b.kasauti_list_off;
    body.appendChild(el("p", null, "Because it gives you an opinion, and you are about to pay on it. Kasauti gives you the record: which list names the site, which registry holds a different address, when the domain was registered, each with a link where there is one. If the records don't settle it, it says so."));
    body.appendChild(el("p", null, "A chatbot is good at this, though. We asked Claude Sonnet about " + n + " cloned journals, with no web access, once with the clone's site and once with the real one. Kasauti ran with the clone list off:"));
    body.appendChild(table([["", "Chatbot", "Kasauti, list off"],
      ["Clones flagged", of(a.clone.clone), of(k.clone.likely_clone)],
      ["Real sites confirmed", of(a.original.real), of(k.original.match)],
      ["Real sites called a clone", of(a.original.clone), of(k.original.likely_clone)]]));
    body.appendChild(el("p", null, "The chatbot flagged more clones than Kasauti's rules did. It may have seen the public list in training; we can't tell. With the list on, Kasauti flags all " + n + ", because they are on it."));
    body.appendChild(el("p", "hint", "Run on " + b.ran + " with " + b.models.join(", ") + ". We asked for a one-word answer, so this compares answers, not explanations. Reproduce it with python3 backtest/chatbot.py."));
    $("chatbot").hidden = false;
  }

  function backtest(b) {
    var c = b.summary.clone, o = b.summary.original, body = $("bt-body");
    var pct = function (n, t) { return (n || 0) + " of " + t + " (" + Math.round(100 * (n || 0) / t) + "%)"; };
    body.appendChild(el("p", null, "A site on the Retraction Watch list is always called a clone, because the list is checked first. The harder question is a clone nobody has reported yet. So this test switches the list off and runs Kasauti on every listed clone, and on the real journals' own sites, using only the registry and domain-age rules."));
    body.appendChild(table([["", "Known clones (" + c.total + ")", "Real journals' sites (" + o.total + ")"],
     ["Called a probable clone", pct(c.likely_clone, c.total) + " caught", pct(o.likely_clone, o.total) + " false alarms"],
     ["Said it matches the record", pct(c.match, c.total) + " wrongly passed", pct(o.match, o.total) + " confirmed"],
     ["Can't confirm", pct(c.unconfirmed, c.total), pct(o.unconfirmed, o.total)]
    ]));
    body.appendChild(el("p", null, "The trade-off: Kasauti says \u201ccan't confirm\u201d far more often than it guesses. The " + (c.match || 0) + " wrong passes are the worst result here. In each one a registry holds the clone's address as the journal's home page, so the check agreed with a record that was already wrong. With the list switched back on, all " + c.total + " are caught."));
    if (b.list_on) body.appendChild(el("p", null, "We also ran it with the list on, but with each clone's own entry taken out, as if nobody had reported it yet. Kasauti then called " + pct(b.list_on.clone.likely_clone, b.list_on.clone.total) + " a probable clone, because the list still shows when a journal has been cloned before."));
    body.appendChild(el("p", "hint", "Run on " + b.ran + " against the list as updated " + b.list_updated + " (" + b.entries + " entries). Only entries with a usable address for the real journal are in the second column. Reproduce it with python3 backtest/run.py."));
    $("backtest").hidden = false;
  }

  $("go").addEventListener("click", function () {
    var text = $("text").value.trim();
    if (!text) { fail("Paste an email, a link or an ISSN first."); $("text").focus(); return; }
    run(chosenCase && chosenCase.text === text ? { "case": chosenCase.id } : { text: text });
  });
  ["en", "hi"].forEach(function (code) {
    $("lang-" + code).addEventListener("click", function () {
      if (lang === code) return;
      lang = code; $("lang-en").setAttribute("aria-pressed", String(code === "en")); $("lang-hi").setAttribute("aria-pressed", String(code === "hi"));
      if (last && !$("result").hidden) run(last);  // show the same check again in the other language
    });
  });
  $("text").addEventListener("input", function () { document.querySelectorAll(".chip").forEach(function (c) { c.setAttribute("aria-pressed", "false"); }); });

  fetch("/api/cases").then(function (r) { return r.json(); }).then(function (j) {
    var box = $("chips"); box.textContent = "";
    j.cases.forEach(function (c) {
      var b = el("button", "chip"); b.type = "button"; b.setAttribute("aria-pressed", "false");
      b.appendChild(document.createTextNode(c.label)); b.appendChild(el("small", null, c.hint));
      b.addEventListener("click", function () {
        document.querySelectorAll(".chip").forEach(function (x) { x.setAttribute("aria-pressed", "false"); });
        b.setAttribute("aria-pressed", "true"); chosenCase = c; $("text").value = c.text; run({ "case": c.id });
      });
      box.appendChild(b);
    });
    if (!j.cases.length) box.appendChild(el("span", "hint", "No samples are bundled."));
    if (j.chatbot) chatbot(j.chatbot);
    if (j.backtest) backtest(j.backtest);
  }).catch(function () { $("chips").textContent = ""; $("chips").appendChild(el("span", "hint", "Samples could not be loaded. You can still paste your own text.")); });
})();
