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
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/runs:/app/runs" tender-radar approve runs/<run folder> kr-alio-3f9a1c2e7b --by "Your Name" --decision approve --note "Fits our 24 kV range"
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/runs:/app/runs" tender-radar status runs/<run folder>
```

Each tender in the report has an ID for this. It stays the same from day to day while the tender's title, buyer and closing date do. The decision is appended to `approvals.jsonl` in that run's folder, with the SHA-256 of both report files (`report.md` and `report.json`), so it shows exactly what the person approved; `status` flags either file changed after the decision. Approving a NO-GO is how a person overrules the agent: the NO-GO table gives each tender's ID, and `status` lists a NO-GO once someone has decided on it. The name is typed, not verified, and approvals do not yet carry over to the next day's run.

### Options

| Option | Effect |
|---|---|
| `--selection screened` | Default. Claude Sonnet assesses notices with a product search term, plus those Claude Haiku flags among the open titles without one posted since the last complete screened run. Set in `config/model.toml` |
| `--selection keywords` | Only notices with a product search term |
| `--selection compare` | Both, as two reports from one run |
| `--selection none` | Download and shortlist only; no Claude |
| `--from-run <folder>` | Reuse the source files saved in an earlier run instead of downloading |
| `--dataset <file>` | Run on a local test dataset instead of the live sources |

## What it does

1. **Collect** (code). Downloads the bid list of ALIO, which covers Korean public institutions such as KEPCO and Korail (not the national KONEPS system), and the Hong Kong GLD tender feed after checking each site's `robots.txt` and AI opt-out signals. Saves the exact files.
2. **Select** (code). Keeps open notices with a product search term. The terms are in `config/product_profile.toml`. Capital-letter terms such as GIS match only as whole words. There are no per-word ignore rules: Claude's assessment decides, for example, that a GIS database is a service or that a 170 kV GIS is above the scope.
   **Screen** (Claude Haiku, batches of 50). Reads the open titles without a search term that were posted since the last complete screened run (all of them on the first run in an output folder), so a missed day loses nothing, and flags possible fits. It can only add notices, never remove one.
3. **Assess** (Claude Sonnet, one request per notice). General questions in any language: what equipment is named, whether any equipment is bought at all, whether it is a part, how it is bought, what any voltage describes, who may bid, the other requirements the title states, and an English title. Every answer must quote the notice exactly. The fixed instructions are cached, so each later request reads them at a fraction of the price.
4. **Check** (code). Every quote must appear in the notice; spacing, line breaks next to Chinese, Japanese or Korean letters, and dash variants may differ, but letters and digits must match exactly. A quantity or a model code in Claude's English must use only numbers from its quote, or the answer is ignored and listed as not verified. For any other requirement, English with a number that is not in its quote is not shown; the quote is.
5. **Decide** (code). NO-GO only with a checked reason that nothing in scope is bought: Claude quoted that no equipment is bought, all named equipment is outside the scope, or the equipment is above 52 kV. GO needs complete in-scope equipment bought directly, with no doubt. Everything else is REVIEW, with its reasons, including a stated limit on who may bid, a product on Korea's SME-only list, and a tender closing in fewer than 3 days. If the title has a core product search term, Claude's reading alone cannot make it NO-GO, unless Claude quoted that no equipment is bought. Supply through a contractor is its own REVIEW group. Each card shows the days left and, for KEPCO, a note on supplier registration. Each tender also gets a fit class: 3 strong, 2 possible, 1 weak, 0 none. The rules are in `config/assessment.toml`.
6. **Find documents** (code). For GO and REVIEW tenders, finds the buyer's notice and document names. Documents are downloaded only from buyer portals cleared in `config/document_sites.toml`.
7. **Report** (code). Missing requirements say "not in source". Anything else Claude found in a notice's full text that fits no requirement field is listed under "Other information found", quote-checked like the rest. A full text longer than 4,000 characters is read in parts of up to 3,000 characters (set in `config/model.toml`), and the items of all parts are merged, so a fact repeated lot by lot is shown once. The report counts tenders with full documents and with titles only. Lots of one buy (same buyer, closing date, result and title apart from reference code, model and quantity) share one card with a row and an ID per lot. Each card says whether the tender is new (posted since the previous weekday) or carried over (posted earlier, still open). The report opens with a summary: the counts, the tenders closing within 3 days, and a table with one row per GO and REVIEW card. The cards follow in the same order, then the NO-GO table and the notes.

Claude's settings are in `config/model.toml`: Sonnet runs at effort medium, and at xhigh for requirement extraction from full text, which found more key requirements in a test (decision 63). Its instructions are in `config/prompts/`.

The settings files are copied into the Docker image when it is built. After editing one, rebuild the image (`docker build -t tender-radar .`); a running image does not see the change. `config/secrets.env` is never copied.

## Cost

Measured on the live run of 3 December 2026 (runs/20261203T202300824862Z, 19 minutes). Assessment uses Claude Sonnet 5.5, and screening uses Claude Haiku 5.5 on the day's new titles (538 titles, $0.015). The fixed instructions are cached, so each assessment costs about $0.004. The first run in an output folder screens every open title without a search term, so it costs more, mostly in assessing the extra tenders it flags:

| Selection | Claude requests | Estimated cost per run |
|---|---|---|
| screened (default) | 130 (11 Haiku screening, 119 Sonnet assessments) | $0.47 |
| keywords | 74 (30 November, before caching) | about $0.63 |

A source with full notice text adds requirement extraction, about $0.025 per GO or REVIEW tender, at effort xhigh (`docs/04-requirements-test.md`). The live Korean source gives titles only, so it has no extraction requests.

Costs are estimates from token counts and the prices in `config/model.toml`. Each run records its estimate in `agent.json`. Real billing is in the Claude Console. The agent has no spending limit: a run sends every request it needs.

## Limits

- **Specifications.** The Korean source lists titles only. ALIO lists each tender's attachments, but they sit on the buyers' portals, and no portal has passed the access check yet, so technical requirements are "not in source" for every tender. Attachment names and addresses are listed, never opened. See `docs/sources.md`.
- **Selection misses tenders.** On the 28 November data, keywords missed at least 3 tenders that were clearly in scope. The sample is small, and only titles that were assessed could be counted, so the true miss rate is not known. Screening, the default, catches some of these; in a test on the 28 November titles, it caught 6 of the 8 clear fits that the earlier keywords had missed. A weekly sample of unselected titles, read by a person, is the way to measure it.
- **Sources.** Many tenders sit behind supplier logins. Other public sites block automated access, publish no rules or have unclear terms. Every source and the reason it was used or not is in `docs/sources.md`.
- **Fit score.** It is a class decided by code: 3 strong (every GO), 2 possible, 1 weak (no in-scope equipment named), 0 NO-GO. The grouping is this project's choice, and no salesperson has checked it yet.
- **Rerunning.** Claude's answers can differ between runs. In a repeat test, 13 of 179 assessments changed result.

### Test without an API key

`--claude-files <folder>` saves each request to Claude as a file and reads its answer from a file, so the whole pipeline runs with no key and no cost. Reports name the model as "answered from files". `scripts/docker-smoke-test.sh` builds the image and runs it this way.

## Documents

| Document | What it is |
|---|---|
| `docs/01-approach.md` | The approach on one page |
| `docs/03-walkthrough.md` | Notes for the 15-minute walkthrough, with the roadmap |
| `docs/04-requirements-test.md` | How well requirement extraction works, tested on 72 real full-text notices |
| `examples/uk-requirements-test/` | The full agent run on 50 real UK notices: a test, not live data |
| `docs/decision-log.md` | Every decision, why it was made and its evidence |
| `docs/sources.md` | Every source checked, its terms and access signals, and why it was used or not |
| `docs/review-2026-12-01.md` | Our own code review of 1 December; the fixes are in the decision log |
| `docs/questions-for-ming.md` | Our questions to MING Labs; the answers are in `docs/answers for question.txt` and `docs/answers-round-2.txt` |
| `docs/drafts/pcc-consent-request.md` | A draft consent request to Taiwan's procurement agency, for the customer to send |

## Development

```sh
python -m venv .venv
.venv/bin/pip install --no-deps -r requirements.lock
.venv/bin/pip install -e ".[dev]"
.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy && .venv/bin/pytest -q
```

The tests use fake Claude replies and fake websites. They never send a request.

### Code layout

The folders under `src/tender_radar/` follow the steps of a run. Each folder's `__init__.py` says what every file in it does.

| Folder | Step |
|---|---|
| `collect/` | 1. Download the sources after the access checks; ALIO document lookups |
| `selection/` | 2. Search terms, open or closed, and Claude Haiku screening; `selection.json` |
| `assess/` | 3. Requests to Claude Sonnet and the checks on every quote |
| `decide/` | 4. GO, REVIEW or NO-GO, the fit class, and the bidder rules |
| `output/` | 5. The report, its cards and lot groups, and approvals |
| `core/` | Shared by all: the notice record, the errors and the quote rule |

`pipeline.py` runs steps 2 to 5 in order; `__main__.py` is the command line.
