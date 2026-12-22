# Kasauti (कसौटी)

**Is this journal the real one?** Paste a journal's acceptance email, a link or an ISSN. Kasauti checks the site against the journal's registered record and the Retraction Watch list of cloned journals, and shows the evidence for its answer.

**Live:** https://kasauti-two.vercel.app

Built for SLAY HACKS 2026. A fuller README and the demo video are on the way.

## Run it

```bash
python3 server.py
```

Then open http://localhost:8765. It needs Python 3.9 or newer and nothing else.

```bash
python3 -m unittest discover tests
```

## Credits

The clone list is the [Retraction Watch Hijacked Journal Checker](https://retractionwatch.com/the-retraction-watch-hijacked-journal-checker/), created by Anna Abalkina with Retraction Watch. Kasauti reads it from their public sheet at run time. Journal records come from OpenAlex, Crossref and DOAJ. Domain dates come from RDAP.
