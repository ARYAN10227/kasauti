# Kasauti (कसौटी)

**Is this journal the real one?** Paste the acceptance email before you pay the fee.

**Live:** https://kasauti-two.vercel.app (no sign-up, three sample emails ready to click, answers in English or Hindi)

[![Play the Kasauti demo video on YouTube (2:32)](docs/video.png)](https://youtu.be/34fINbMamlE)

**▶ Click the picture to watch the demo (2:32)**, or open https://youtu.be/34fINbMamlE

![Kasauti calling btmsjournal.com a clone, with its evidence listed underneath](docs/clone.png)

A cloned journal copies a real journal's name and ISSN onto its own website, "accepts" papers within days and collects the publishing fee. The real journal has never heard of the paper.

Kasauti takes the email, a link or an ISSN and compares the site with public records. It gives one of four answers and links the source of each finding where there is one:

| Answer | When |
|---|---|
| **Clone** | The site is on the Retraction Watch Hijacked Journal Checker |
| **Probably a clone** | The registries hold a different address, and either the domain is much newer than the journal or the journal has been cloned before |
| **Matches the record** | OpenAlex or DOAJ holds this address, or Retraction Watch names it as the real site |
| **Can't confirm** | Anything else. It says what is missing instead of guessing |

*Kasauti* is Hindi for touchstone, the dark stone used to test whether gold is real.

## Try it in a minute

1. Open the live site and click **A clone**. The email looks normal. The site in it was registered in 2024, and the journal has published since 1879.
2. Click **The real journal**. This journal has been cloned, but the email links to its real site.
3. Click **Can't tell**. The journal is real, but the registry holds another address for it, so Kasauti won't say yes or no.
4. Click **हिंदी** next to the button. The answer, the explanation and the advice switch to Hindi.

We wrote the three sample emails. The sites, journals and registry answers in them are real, and they are saved, so the samples still work if a registry is down.

## Where the AI is, and where it isn't

Rules in code decide the answer. AI does two smaller jobs:

- **Finding the journal's name** in an email too messy for the rules. The name is thrown away unless it appears in the email.
- **Putting the findings into plain words.** The AI sees only our findings, never the email. Code drops its text if it names a site, address or number that isn't in the findings, contradicts the answer, or accuses anyone.

That last check came from testing. The model turned "probably not the real journal" into "is not the real journal", and once called a payment request "likely fraudulent" when the email never mentioned a payment. Both kinds of sentence are now dropped, and each has a test. When the AI's text is dropped or no model answers, you still get the answer and the evidence.

**In Hindi too.** Click **हिंदी** and the AI writes the explanation in Hindi from the same findings. Code checks it the same way, and reads Hindi digits as numbers. It also drops Hindi text that accuses anyone, loses the word शायद (probably) or takes a side when the answer is "can't confirm". The Hindi answer line and advice are fixed translations of ours, and the evidence stays in English so you can match it with the sources.

The models are `gpt-oss-120b` and `gpt-oss-20b`, run by Groq. When one has used up its free daily quota, or its text fails the check, the next one is asked, with `qwen3.8-27b` last.

### How we built it, and where AI lent a hand

Kasauti is our project. We chose the problem, set the direction, tested it and made every call. Claude Code was the helping hand: it wrote code and drafts under our direction, and nothing went public without our say.

| Area | What we did | Where AI lent a hand |
|---|---|---|
| Idea and scope | Aryan picked the idea, set the scope and chose to pitch on sourced proof | Researched the problem and laid out options |
| Building | Aryan led the build and decided what went in; Akash helped with the front end and deployment | Wrote code to our direction |
| Testing | Aryan and Arka tested it | Wrote the automated tests, ran the backtest and tried more inputs on the live site |
| Numbers | Chose to publish every result, including the chatbot beating our rules | Ran the comparisons |
| Hindi | Aryan approved adding Hindi and a Hindi scene in the video | Suggested it and drafted the fixed Hindi lines; the Groq model writes the Hindi explanation |
| Video | Aryan chose the voice and the scenes, and published it | Drafted the script and recorded the screen; the narration is an AI clone of Aryan's own voice |

## How well it works

A site on the Retraction Watch list is always caught, because the list is checked first. The harder question is a clone nobody has reported. So we switched the list off and ran every clone on it, plus the real journals' own sites:

| List switched off | Known clones (486) | Real journals' sites (199) |
|---|---|---|
| Probably a clone | 154 (32%) caught | 8 (4%) false alarms |
| Matches the record | 17 (3%) wrongly passed | 85 (43%) confirmed |
| Can't confirm | 315 (65%) | 106 (53%) |

With the list on, but each clone's own entry removed as if it hadn't been reported yet, it catches 171 of 486 (35%).

**A chatbot flags more clones than our rules do.** We asked Claude Sonnet, with no web access, about 30 of these journals:

| | Chatbot | Kasauti, list off |
|---|---|---|
| Clones flagged | 23 of 30 | 10 of 30 |
| Real sites confirmed | 20 of 30 | 13 of 30 |
| Real sites called a clone | 2 of 30 | 0 of 30 |

It may have seen the public list in training; we can't tell. What Kasauti adds is the record behind the answer, which you can open and check before you pay.

The backtest was last run on 23 December 2026 and the chatbot comparison on 22 December, against the list as updated on 9 November 2026. The counts are in [`backtest/summary.json`](backtest/summary.json) and [`backtest/chatbot.json`](backtest/chatbot.json).

## Run it yourself

You need Python 3.9 or newer and nothing else.

```bash
git clone https://github.com/ARYAN10227/kasauti.git
cd kasauti
python3 server.py
```

Open http://localhost:8765. The AI text is off until you set a key:

```bash
AI_API_KEY=your_groq_key python3 server.py
```

`AI_BASE_URL`, `AI_MODEL` and `AI_READ_MODEL` switch to another provider that uses the OpenAI chat format.

```bash
python3 -m unittest discover tests   # the tests, no network needed
python3 backtest/run.py              # the backtest, asks the public registries
python3 backtest/chatbot.py          # the chatbot comparison, needs Claude Code and run.py's output
```

## How it is built

```mermaid
flowchart TD
    E[Email, link or ISSN] --> R[reader.py<br>finds site, ISSN, name]
    R -- no name found --> T[ai.py<br>AI finds the name]
    T -- kept only if it is in the email --> C
    R --> C[check.py<br>runs the lookups]
    S[(OpenAlex, Crossref, DOAJ,<br>RDAP, Retraction Watch list)] --> C
    C --> V[verdict.py<br>rules decide, no AI]
    V --> X[ai.py<br>AI words the findings<br>in English or Hindi]
    X -- dropped if it adds or contradicts --> P[Page]
    V --> P
```

- `kasauti/verdict.py` holds the rules. It uses no network and no AI, so every rule has a test.
- `kasauti/sources.py` does all the registry lookups. `kasauti/ai.py` does the AI calls and checks what comes back. `kasauti/hindi.py` holds the Hindi wording and its checks.
- `public/` is the page: plain HTML, CSS and JavaScript.
- `api/` holds two Vercel functions. `server.py` runs the same code locally.

## Known limits

- It checks whether the **site** is the real one. It does not say whether the journal is any good.
- Registries can be wrong. In all 17 wrong passes above, a registry held the clone's address as the journal's home page.
- "Can't confirm" is the most common answer for a clone nobody has reported.
- It does not check claims such as "Scopus indexed" yet.
- A bare link works only when the journal's name is in the address and the registry holds that same site. That guess can confirm a site but never accuse one. Otherwise Kasauti asks for the ISSN or the whole email.
- Endings such as `ac.in` come from a short list and a general rule, not the full Public Suffix List.
- The rate limit lives in each server copy's memory, so it is best effort. If the free AI quota runs out, answers come without the AI text.
- In Hindi, the page, the answer, the explanation and the advice are translated, but the evidence stays in English. The checks on Hindi text are cruder than the English ones, so more explanations are dropped.

## Privacy

Kasauti has no database and does not store what you paste. To limit abuse, the server keeps a visitor's network address in memory for one minute and allows 12 live checks in that time. Your email goes to Groq only when the rules can't find the journal's name. The findings, which include the site's address, go to Groq to be worded. The ISSN or journal name goes to OpenAlex, Crossref and DOAJ, and the site's domain goes to RDAP.

## Credits

- [Retraction Watch Hijacked Journal Checker](https://retractionwatch.com/the-retraction-watch-hijacked-journal-checker/), created by Anna Abalkina with Retraction Watch. We found no licence on it, so this repo holds no copy of the list. Kasauti reads their public sheet when it runs, and the saved samples keep only the entries they use.
- Journal records: [OpenAlex](https://openalex.org), [Crossref](https://www.crossref.org) and [DOAJ](https://doaj.org). Domain dates: RDAP.
- Claude Code was our coding assistant. It wrote code, tests and docs under our direction; the idea, the decisions and the testing are ours.
- The narration in the demo video is an AI clone of Aryan's own voice, made on his own computer.

## Team

| Who | What they did |
|---|---|
| [Aryan Raj](https://github.com/ARYAN10227) | Team lead: the idea, backend, testing, deployment and the video |
| [Akash Deep](https://github.com/akashdeep62992-star) | Helped with the front end and deployment |
| [Arka Prabha](https://github.com/Arzentavis) | Helped with testing |

Built for SLAY HACKS 2026.

MIT licence.
