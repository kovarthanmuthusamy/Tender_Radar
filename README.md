# Tender radar

An agent that watches public tenders in South Korea and Hong Kong, decides GO, REVIEW or NO-GO for medium- and low-voltage switchgear, distribution boards and power monitoring systems, pulls the requirements it can trace to the source, and writes a report for the account manager.

**Nothing reaches a buyer.** The program has no code that contacts anyone. A person approves or rejects each tender with the `approve` command, and that decision is recorded.

## Run it

You need Docker, internet access and an Anthropic API key.

```sh
docker build -t tender-radar .
docker run --rm --user "$(id -u):$(id -g)" -e ANTHROPIC_API_KEY -v "$PWD/runs:/app/runs" tender-radar
```

`--user` lets the container write its output to your `runs/` folder (needed on Linux). Set `ANTHROPIC_API_KEY` in your shell first. The key is read only from that variable. It is never written to a file, log or report.

Each run downloads today's notices and writes a new folder under `runs/`:

| File | What it is |
|---|---|
| `report.md` | The account manager's report |
| `report.json` | The same content, for checking |
| `selection.json` | Every open notice and why it was or was not selected |
| `kr-alio/`, `hk-gld/` | The exact source files, with their SHA-256 and access checks |
| `claude.jsonl` | Every request to Claude and its reply |
| `documents/` | Every response from the document lookups |
| `agent.json` | Counts, time and estimated cost |

Exit code 0 means every step worked. 2 means the result is incomplete, for example a source could not be read or Claude could not assess everything; the report says what is missing. 1 means the run could not start.

### Approve or reject a tender

```sh
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/runs:/app/runs" tender-radar approve runs/<run folder> kr-alio-1234 --by "Your Name" --decision approve --note "Fits our 24 kV range"
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/runs:/app/runs" tender-radar status runs/<run folder>
```

Each tender in the report has an ID for this. The decision is saved in `approvals.jsonl` with the report's SHA-256, so it shows exactly what the person approved. The name is typed, not verified.

### Options

| Option | Effect |
|---|---|
| `--selection screened` | Default. Claude Sonnet assesses notices with a product search term, plus those Claude Haiku flags among the day's new open titles without one. Set in `config/model.toml` |
| `--selection keywords` | Only notices with a product search term |
| `--selection compare` | Both, as two reports from one run |
| `--selection none` | Download and shortlist only; no Claude |
| `--from-run <folder>` | Reuse the source files saved in an earlier run instead of downloading |
| `--dataset <file>` | Run on a local test dataset instead of the live sources |

## What it does

1. **Collect** (code). Downloads the Korean ALIO bid list and the Hong Kong GLD tender feed after checking each site's `robots.txt` and AI opt-out signals. Saves the exact files.
2. **Select** (code). Keeps open notices with a product search term. The terms are in `config/product_profile.toml`. Capital-letter terms such as GIS match only as whole words. An ignore rule drops GIS hits for mapping and software, or where every stated voltage is above 52 kV. Dropped hits are listed with their reason in `selection.json`.
   **Screen** (Claude Haiku, batches of 50). Reads the day's new open titles without a search term and flags possible fits. It can only add notices, never remove one.
3. **Assess** (Claude Sonnet, one request per notice). Names the equipment, whether it is a part, how it is bought, what any voltage describes, the requirements the title states and an English title. Every answer must quote the notice exactly.
4. **Check** (code). Every quote must appear in the notice. Every number in a requirement must appear in its quote. Anything else is ignored and listed as not verified.
5. **Decide** (code). NO-GO only with a checked reason that nothing in scope is bought: a service only, excluded equipment, or equipment above 52 kV. GO needs complete in-scope equipment bought directly, with no doubt. Everything else is REVIEW, with its reasons. Supply through a contractor is its own REVIEW group. Each tender also gets a fit class: 3 strong, 2 possible, 1 weak, 0 none. The rules are in `config/assessment.toml`.
6. **Find documents** (code). For GO and REVIEW tenders, finds the buyer's notice and document names. Documents are downloaded only from buyer portals cleared in `config/document_sites.toml`.
7. **Report** (code). Missing requirements say "not in source". The report counts tenders with full documents and with titles only.

Claude's settings, including the spending limit per run, are in `config/model.toml`. Its instructions are in `config/prompts/`.

## Cost

Measured on the live run of 30 November 2026 (runs/20261130T190823406455Z, 16 minutes). Assessment uses Claude Sonnet 5.5, and screening uses Claude Haiku 5.5 on the day's new titles (335 titles, $0.01):

| Selection | Claude requests | Estimated cost per run |
|---|---|---|
| screened (default) | 92 (7 Haiku screening, 85 Sonnet assessments) | $0.74 |
| keywords | 74 | about $0.63 |

Costs are estimates from token counts and the prices in `config/model.toml`. Real billing is in the Claude Console. A run stops sending requests at $5.

## Limits

- **Specifications.** The Korean source lists titles only. No buyer portal has passed the access check yet, so technical requirements are "not in source" for every tender. See `docs/sources.md`.
- **Selection misses tenders.** On the 28 November data, keywords missed at least 3 tenders that were clearly in scope. The sample is small, and only titles that were assessed could be counted, so the true miss rate is not known. Screening, the default, catches some of these; in a test on the 28 November titles, it caught 6 of the 8 clear fits that the earlier keywords had missed. A weekly sample of unselected titles, read by a person, is the way to measure it.
- **Sources.** Many tenders sit behind supplier logins. Other public sites block automated access, publish no rules or have unclear terms. Every source and the reason it was used or not is in `docs/sources.md`.
- **Fit score.** It is a class decided by code: 3 strong (every GO), 2 possible, 1 weak (no in-scope equipment named), 0 NO-GO. The grouping is this project's choice, and no salesperson has checked it yet.
- **Rerunning.** Claude's answers can differ between runs. In a repeat test, 13 of 179 assessments changed result.

### Test without an API key

`--claude-files <folder>` saves each request to Claude as a file and reads its answer from a file, so the whole pipeline runs with no key and no cost. Reports name the model as "answered from files". `scripts/docker-smoke-test.sh` builds the image and runs it this way.

## Development

```sh
python -m venv .venv
.venv/bin/pip install --no-deps -r requirements.lock
.venv/bin/pip install -e ".[dev]"
.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy && .venv/bin/pytest -q
```

The tests use fake Claude replies and fake websites. They never send a request.
