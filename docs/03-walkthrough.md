# Walkthrough notes (15 minutes)

Speaker notes for MING Labs: time, what to show, what to say. Every number comes from a run folder or document named here. Do not round any number up; if one is questioned, open its source.

**Before the call:**
- Run once on the day: `docker run --rm --user "$(id -u):$(id -g)" -e ANTHROPIC_API_KEY -v "$PWD/runs:/app/runs" tender-radar`. If it fails, show the delivered run of 3 December, `runs/20261203T213823444166Z` (`02-live-run-2026-12-03` in the submission).
- Have open: that run's `report.md`, `docs/01-approach.md`, `docs/decision-log.md`, `config/bidder_rules.toml`.

---

## 0:00–1:30 · The idea in one line
**Say:**
- "The model reads, code decides."
- "Claude answers narrow questions about each tender, and every answer must quote the source exactly. Code checks every quote and number, then decides GO, REVIEW or NO-GO and writes the brief. A person approves with one command; the program has no code that contacts anyone."

**Why it matters to them:** their gate is "one invented fact fails". This design makes an invented fact hard to produce and easy to find.

## 1:30–4:30 · Show a real run
**Show:** the top of `report.md` (At a glance, then the GO and REVIEW tables: one row each, with days left and why not GO) and the first GO card, G1. On the card, point at:
- the approval ID
- the title with its translation labelled "MT" (machine translation, not evidence)
- buyer and closing date with their source field names
- the fit class, the days left (⚠ within 3 days), and the KEPCO registration note, printed once under Notes and referenced from each card
- quotes in backticks, "not in source", and the source link

**Say:**
- "Each tender traces to the record number and the SHA-256 of the file we downloaded."
- "Delivered run on 3 December: 2,898 open tenders, 122 assessed, 26 GO, 59 REVIEW, 37 NO-GO, 19 minutes, $0.48. Every REVIEW states its reason." It was run locally. The submitted Docker image, run the same evening in an empty folder, screened all 2,806 titles without a search term and gave 206 assessed, 26 GO, 107 REVIEW, 73 NO-GO, exit 0, $0.81.

**Show:** `selection.json`. "Every open notice is listed with why it was or was not selected. Nothing is dropped silently."

## 4:30–7:30 · Where we chose differently, and why
**1. No cap of 20.** "Every match is assessed; the order handles reading. A cap drops tenders without telling anyone, and your regional lead said missing one costs more than reading ten."

**2. NO-GO is rare on purpose.** "NO-GO needs a checked reason that nothing in scope is bought: a service only, excluded equipment, or above 52 kV. Doubt is REVIEW, grouped: through a contractor, spare parts and kits, other doubts, and last, no in-scope equipment named. That serves both voices: wide selection, tidy presentation."

**3. Keywords and a cheap model, together.**
- "Keywords alone missed real tenders: 분전함 boxes, and 配電設備 in Taiwan, where they found 1 of 3 clear fits. Haiku alone said 'no' to 3 relevant tenders that keywords caught. So we use both, and screening can only add."
- "Haiku screens only the day's new titles: 538 for $0.015 on 3 December. A missed day is caught up on the next run."

**4. Specs from titles only, said plainly.**
- "For Korea, 0 of 85 GO and REVIEW tenders had full documents on 3 December, and the report says so. 325 of ALIO's 331 attachment files sit on buyer portals that are not cleared; we list them and open none."
- "Extraction is built and tested on full-text sources, shown as a test, not live data."
  - **Show:** `examples/uk-requirements-test/report.md`: 50 real UK electrical notices (Find a Tender, Open Government Licence).
  - "Of 233 key requirements marked by a separate labeller, 94% reached the card and 84% under the right field. Every quote is checked word for word."
  - "Extraction runs at a higher effort than assessment: on full text it found 19 more key requirements; on titles a higher effort changed nothing."
  - "About 1 in 16 key requirements is still missed, so the card always links the full notice." Details: `docs/04-requirements-test.md`.

## 7:30–10:30 · Things we found on real data (the honest part)
Show `docs/decision-log.md`, entries 17, 21, 23, 26, 47 and 57.

- **"GIS":** 24 selections on the first live run, none GO: the university DGIST, mapping software, 170 kV GIS. Whole-word matching and an ignore rule fixed it; the general questions later replaced the ignore rule (entry 47), and Claude now decides those 12 GIS titles correctly by itself.
- **Meter-reading computers rated GO:** our "power metering" definition let handheld readers through. Meters now have their own category and go to REVIEW.
- **Korean SME-only products:** distribution boards, enclosed switchboards and motor control panels are SME-only until 2027-12-31, binding on KEPCO and other public institutions. When the rule was added, 6 of 22 GOs on the 30 November data became REVIEW, with the law cited in `config/bidder_rules.toml`. Load-break switches are not on the list.
  - **Ask them:** "Does your client sell in Korea through a local SME partner? Then those boards are real opportunities."
- **"(일반)" read as a restriction:** in the first Docker run, Claude listed "(일반)", which means open to all, as a bidder limit, so 6 lots went to REVIEW (not NO-GO, so nothing was lost). The question now asks only for limits: on 35 real titles, (일반) was GO 17 of 17 and (지역) REVIEW 16 of 16.
- **From patches to general questions** (entry 47): "Each early fix was a word list for one dataset. We replaced them with general questions, such as 'does this contract buy any equipment? quote it', and tested both on 165 labelled tenders from Korea and Taiwan. The general version caught the same 26 of 26 clear fits, one more correct GO, one less false REVIEW, with no word lists."
- **A limit we kept** (entry 57): NO-GO for "excluded equipment" rests on Claude's category; a quote proves the words, not the category. On 3 December, 6 of 37 NO-GOs rested on "other equipment" alone: two portable partial-discharge test kits, two LED light fittings, a lift and grounding rods. On 2 December it was 13 of 32, and a contactor, a current indicator and a substation diagnosis system were among them.
  - **Ask them:** "Sending all 13 to REVIEW makes the list noisier every day. Do you agree with keeping them NO-GO?"

**Say:** "Each fix came from reading real output, and each has a test."

## 10:30–12:30 · Sources and the law
**Say:**
- "We used only sources whose terms allow automated use: ALIO, the bids of Korean public institutions such as KEPCO and Korail (not KONEPS), and Hong Kong's GLD feed, which had no matching tenders this week."
- "**Taiwan:** the portal forbids putting its content into a retrieval system without consent. We drafted the request for the customer to send. Its open-data files are two months late, so we used them as a test set."
- "**Hong Kong e-Tendering:** the terms limit use to preparing tenders, so the account belongs to the customer."
- "**In production,** the customer's supplier logins feed the same collection step. Assessment does not change."

## 12:30–14:00 · Will it rerun without us?
**Show:** the README exit codes (0 complete, 2 incomplete with the reason, 1 could not start) and `agent.json`.

**Say:**
- "Every request to Claude and its reply is in `claude.jsonl`. Without a key, `--claude-files` runs the whole pipeline and saves each request as a file; we replayed real answers through it with new rules, at no cost."
- **Be honest:** "Claude's answers vary a little: in a repeat test, 13 of 179 assessments changed result. That is why code decides from checked quotes, and every REVIEW states its reason."

## 14:00–15:00 · How to measure it, and next steps
**Measures** (`docs/01-approach.md`): missed tenders from a weekly sample of unselected titles; noise as the share of GO and REVIEW the account manager rejects (`approvals.jsonl`); facts without a quote in the source (zero by the check, spot-checked by a person); the exit code; full documents against titles only.

**Next:** the customer's portal accounts, for specifications; a month of approvals, to check the fit classes.

**Roadmap** (from `docs/review-2026-12-01.md`; one slide, not read out):
- **Store runs in SQLite**, about a day: reuse unchanged assessments (lower cost, stable answers), approvals that carry over, "changed since yesterday" on each card.
- **A scheduler with an alert** on any non-zero exit code.
- **Approval where the account manager already works:** a shared sheet, a ticket per tender, or a web form with login.
- **A better report:** HTML or a spreadsheet, and a daily digest of new and changed tenders.
- **Cheaper calls:** the Message Batches API at half price if a report can wait up to a day (no model fallback there); real costs from the Usage API.
- **Standard libraries for the plumbing:** `httpx`, `tenacity`, `protego`, `pydantic`, JSON `logging`, `zoneinfo` and `holidays`.
- **Korean specifications first:** the PPS (조달청) bid-notice API on data.go.kr is free, lists no usage restrictions and links the specification attachments. Open: a key for a foreigner, access from outside Korea, and the g2b terms for attachment downloads. Apify's Korean actors wrap this same API; its Japanese ones read kkj.go.jp, which disallows all crawlers.
- **Brittle points:** ALIO's download and undocumented detail requests can change without notice; a daily format check with an alert mitigates it.

---

## Hard questions: short answers
**"Why not an autonomous agent with tools?"** The steps are fixed and must give the same result every day. The model is used where language is the problem; plain code is cheaper, easier to audit and can't wander off-task.

**"Your GOs look the same."** 23 of the 26 GOs are KEPCO tenders, 16 of them lots of one load-break switch buy, each biddable. Lots share one card with a row and an ID per lot. **Ask them:** is the client registered with KEPCO, which is reported to accept only pre-registered suppliers?

**"Is the English invented?"** It is Claude's wording; every number in it is checked against the quote, the original quote is beside it, and every translation is labelled "MT", machine translation, which the report says is not evidence.

**"Why is so little NO-GO?"** Your rule: NO-GO only if bidding has closed or nothing in scope is bought. Everything uncertain is REVIEW, with its reason, in groups that can be skimmed.

**"Why Haiku for screening?"** On the same 3,157 titles, Haiku and Sonnet found the same 4 of 8 clear fits that keywords missed: $0.10 against $0.99. Assessment stays on Sonnet.

**"What does a day cost?"** $0.48 on 3 December: 133 requests (11 Haiku, 122 Sonnet), 19 minutes. Cached instructions make an assessment about $0.004; full notice text adds about $0.025 per tender. There is no spending limit; each run records its estimated cost in `agent.json`.

**"What if ALIO changes its format?"** Records that cannot be parsed are rejected and listed. If a source fails, the run exits with code 2 and names it; it never reports "no tenders" by mistake.

**"Japan? China?"**
- Japan's procurement portal sends even its robots.txt to a login page. kkj.go.jp has an API in the government catalogue, but its robots.txt disallows all crawlers, so it is the customer's question, not something we work around.
- JETRO is not accessible to us: its terms forbid reuse without prior permission, and on 2 December its site refused our requests (HTTP 403).
- Mainland China blocked our requests. All are in `docs/sources.md`.

**"Why a fit class of 0 to 3, not a number like 87?"** A finer number needs validated weights; ours were made up, so we removed them. The class comes from checked facts, tenders within a class are ordered by closing date, and approvals will show whether "possible" tenders are accepted.
