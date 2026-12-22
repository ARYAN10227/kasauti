# Kasauti

Paste a journal's acceptance email, a link or an ISSN. Kasauti says whether the site is the journal's real one or a clone.

- Stack: Python standard library only (no pip installs), one page in `public/`, one Vercel Python function in `api/`.
- `kasauti/verdict.py` holds the rules and stays pure: no network, no AI. One test per rule in `tests/`.
- Code decides the verdict. AI may only read text into fields and word the explanation, and code checks what it returns.
- Run tests: `python3 -m unittest discover tests`. Run locally: `python3 server.py`.
- The Retraction Watch list is fetched from their public sheet at run time. Do not commit a copy of it.
- Every number in the README must come from `backtest/` output.
- Commit messages describe the change. No AI attribution lines in commits or PRs.
- No keys in the repo. Keys live in the host's environment settings.
