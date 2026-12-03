# Tender radar: submission

The three deliverables from the brief, plus the agent as a ready-built Docker image so you can rerun it.

| Brief | Where |
|---|---|
| 01 One page: the approach | `01-approach.pdf` |
| 02 A working slice: 20+ real, live tenders | `02-live-run-2026-12-03/report.md` |
| 03 The 15-minute walkthrough | In the call |
| Rerun on the next day's tenders | `tender-radar-image.tar.gz`. See "Run it" below |

## Run it

You need Docker, internet access and an Anthropic API key.

```sh
docker load -i tender-radar-image.tar.gz
export ANTHROPIC_API_KEY=<your key>
mkdir -p runs
docker run --rm --user "$(id -u):$(id -g)" -e ANTHROPIC_API_KEY -v "$PWD/runs:/app/runs" tender-radar
```

- `--user` lets the container write its output to your `runs/` folder (needed on Linux).
- The key is read only from `ANTHROPIC_API_KEY`. It is never written to a file, log or report.
- The image is built for x86-64 Linux (`linux/amd64`). On a Mac with Apple silicon, Docker Desktop runs it under emulation, which is slower.
- The first run in a new `runs/` folder screens every open title once: about 40 minutes and under $1. Later runs screen only the titles posted since the last complete run.

Each run downloads that day's notices and writes a new folder under `runs/`:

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

**The next day's run:** use the same `runs/` folder. A run screens only the titles posted since the last complete screened run in that folder. The first run in an empty folder screens every open title without a search term, so it costs more.

### Approve or reject a tender

```sh
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/runs:/app/runs" tender-radar approve runs/<run folder> <tender ID> --by "Your Name" --decision approve --note "Fits our 24 kV range"
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/runs:/app/runs" tender-radar status runs/<run folder>
```

- Each tender in the report has an ID for this, including each row of the NO-GO table. It stays the same from day to day while the tender's title, buyer and closing date do.
- The decision is appended to `approvals.jsonl` in that run's folder, with the SHA-256 of both report files, so it shows exactly what the person approved. `status` flags either file changed after the decision.
- Approving a NO-GO is how a person overrules the agent. `status` lists a NO-GO once someone has decided on it.
- The name is typed, not verified, and approvals do not yet carry over to the next day's run.
- Nothing is sent to any buyer. The program has no code that contacts anyone.

### Options

Add these after `tender-radar` in the `docker run` command:

| Option | Effect |
|---|---|
| `--selection screened` | Default. Claude Sonnet assesses notices with a product search term, plus those Claude Haiku flags among the open titles without one posted since the last complete screened run |
| `--selection keywords` | Only notices with a product search term |
| `--selection compare` | Both, as two reports from one run |
| `--selection none` | Download and shortlist only; no Claude |

## Cost

Estimated total per daily run, from the live run (119 tenders assessed, 83 of them GO or REVIEW):

| Run | Total per run | Per tender |
|---|---|---|
| Without documents: requirements from the titles (the current sources) | $0.47 | about $0.004 |
| With documents: requirements also read from each GO and REVIEW tender's full text | about $2.50 | about $0.028 per GO or REVIEW tender; about $0.004 for the rest |

Reading the full text adds about $0.024 per GO or REVIEW tender, as measured on 50 real UK notices; longer documents cost more. Each run records its own estimate in `agent.json`.

## 02: the live run of 3 December 2026

- **Run at** 2026-12-03 20:23:05 UTC, on ALIO (South Korea, public institutions) and the GLD tender feed (Hong Kong), with the same code that is in the image.
- **Result:** 119 tenders assessed: GO 25, REVIEW 58, NO-GO 36. 130 Claude requests, estimated cost $0.47, 19 minutes. Exit code 0: every title was screened and every selected tender assessed. One document lookup timed out at ALIO; the report counts it under "document lookup failed".
- **What each tender shows:**
  - **GO and REVIEW,** in `report.md`: first a summary table, one row each with closing date, days left and why not GO; then one card each, with fit class, key requirements, reasoning with exact source quotes, source link and a trace to the record in the saved source file. Days left are counted from the run date.
  - **NO-GO:** one table in `report.md`, with buyer, closing date and the checked reason. Each row has the tender's ID, so a person can overrule it. Its fit (0), reasoning and trace are in `report.json`, which holds all 119 tenders.
- **Requirements come from titles only.** The live Korean source gives titles only, and the report says so for all 83 GO and REVIEW tenders. Extraction from full notice text is shown separately, as a labelled test on 50 real UK notices:
  - `examples/uk-requirements-test/`
  - `docs/04-requirements-test.md`
- **Also run inside the submitted image,** in an empty `runs/` folder: exit code 0. A first run screens every open title once (2,806 here), so it assessed 200 tenders: GO 26, REVIEW 103, NO-GO 71. 257 Claude requests, estimated cost $0.80, 36 minutes. Later runs screen only the titles posted since the last complete run.

### Evidence files

| File | What it is |
|---|---|
| `report.md`, `report.json` | The report, and the same content as JSON |
| `agent.json` | Counts, time and estimated cost |
| `selection.json` | Every open notice, and why it was or was not selected |
| `kr-alio/bid-list.csv` | The exact file downloaded from ALIO (EUC-KR): title, buyer, closing date, posted date |
| `kr-alio/fetch.json`, `hk-gld/fetch.json` | URL, time, SHA-256 and access checks for each download |
| `hk-gld/feed-contacts-removed.xml` | The Hong Kong feed with only the `Email`, `TelephoneNumber` and `Fax` fields emptied, in all 45 records |

`bid-list.csv` matches the SHA-256 in its `fetch.json`. The Hong Kong copy does not, because the staff contact details were removed. The original feed, `claude.jsonl` (every request to Claude and its reply) and the document lookup responses are kept locally and are available on request.

## Limits

- **Specifications.** The Korean source lists titles only. ALIO lists each tender's attachments, but they sit on the buyers' portals, and no portal has passed the access check yet, so technical requirements are "not in source" for every tender. Attachment names and addresses are listed, never opened. See `docs/sources.md`.
- **Selection misses tenders.** On the 28 November data, keywords missed at least 3 tenders that were clearly in scope. The sample is small, and only titles that were assessed could be counted, so the true miss rate is not known. Screening, the default, catches some of these; in a test on the 28 November titles, it caught 6 of the 8 clear fits that the earlier keywords had missed. A weekly sample of unselected titles, read by a person, is the way to measure it.
- **Sources.** Many tenders sit behind supplier logins. Other public sites block automated access, publish no rules or have unclear terms. Every source and the reason it was used or not is in `docs/sources.md`.
- **Fit score.** It is a class decided by code: 3 strong (every GO), 2 possible, 1 weak (no in-scope equipment named), 0 NO-GO. The grouping is this project's choice, and no salesperson has checked it yet.
- **Rerunning.** Claude's answers can differ between runs. In a repeat test, 13 of 179 assessments changed result.

## Settings

`config/` is a read-only copy of the settings built into the image: the product scope and search terms (`product_profile.toml`), the decision rules (`assessment.toml`), the bidder rules, the buyer portals and whether each is cleared (`document_sites.toml`), the models and prices (`model.toml`), and Claude's instructions (`prompts/`). Editing this copy does not change the image; a change needs a new image.

## Documents

| Document | What it is |
|---|---|
| `01-approach.pdf` | The approach on one page |
| `docs/decision-log.md` | The ten key decisions and why they were made |
| `docs/sources.md` | The two sources used, their terms and access signals, and why the other sources checked are not used |
| `docs/04-requirements-test.md` | How well requirement extraction works, tested on 72 real full-text notices |
| `examples/uk-requirements-test/` | The full agent run on 50 real UK notices: a test, not live data |

The full decision log, the full source check with every request, and the local run folders are available on request.

## What is not included

- The confidential brief.
- API keys.
- The source code and build files as separate files. They are inside the image, and available on request.
- The tests, the CI setup and the development scripts.
- Our questions to you and your answers, our internal code review, the walkthrough notes and a draft consent request to Taiwan's procurement agency.
- Run output other than the files above.
