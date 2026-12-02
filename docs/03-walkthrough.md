# Walkthrough notes (15 minutes)

These are speaker notes for presenting to MING Labs. Each block gives the time, what to show, and what to say. Every number comes from a run folder or document named here. Do not round any number up. If one is questioned, open its source.

**Before the call:**
- Run once on the day: `docker run --rm --user "$(id -u):$(id -g)" -e ANTHROPIC_API_KEY -v "$PWD/runs:/app/runs" tender-radar`.
- Keep the new run folder open. If anything fails, show the final Docker run of 2 December, `runs/20261202T163948435307Z`.
- Have these open:
  - `report.md` from that run
  - `docs/01-approach.md`
  - `docs/decision-log.md`
  - `config/bidder_rules.toml`

---

## 0:00–1:30 · The idea in one line
**Say:**
- "The model reads, code decides."
- "Claude answers narrow questions about each tender, and every answer must quote the source exactly. Code checks every quote and number, then decides GO, REVIEW or NO-GO and writes the brief. A person approves with one command, and the program has no code that contacts anyone."

**Why this matters to them:** their gate is "one invented fact fails". This design makes an invented fact hard to produce and easy to find.

## 1:30–4:30 · Show a real run
**Show:** the top of today's `report.md`: the Run section, Document coverage, and the first GO card.

**Point at, on one card:**
- the tender ID used for approval
- the original title with its machine translation, labelled "not evidence"
- the buyer and the closing date with its source field name
- the fit class (3 strong, 2 possible, 1 weak, 0 none) with its meaning in words
- the days left, and on KEPCO cards the eligibility line about supplier registration
- the reasoning, where every fact has its quote in backticks
- "not in source" for anything the title does not state
- the source link

**Say:**
- "Each tender traces to the record number and the SHA-256 of the file we downloaded."
- "The final run in Docker on 2 December: 2,689 open tenders, 114 assessed, 27 GO, 55 REVIEW, 32 NO-GO, 18 minutes, $0.46. Every REVIEW states its reason."

**Show:** `runs/<run>/selection.json`. "Every open notice is listed with why it was or was not selected. Nothing is dropped silently."

## 4:30–7:30 · Where we chose differently, and why
**1. No cap of 20.**
- "Every match is assessed; the order handles reading. A cap drops tenders without telling anyone, and your regional lead said missing one costs more than reading ten."

**2. NO-GO is rare on purpose.**
- "NO-GO needs a checked reason that nothing in scope is bought: a service only, excluded equipment, or above 52 kV. Doubt is REVIEW, and REVIEW is grouped:"
  - supplied through a contractor
  - spare parts and kits
  - other doubts
  - and last, "No in-scope equipment named"
- "That is how we serve both voices: wide selection, and a tidy presentation."

**3. Keywords and a cheap model, together.**
- "Keywords alone missed real tenders: 분전함 boxes, and 配電設備 in Taiwan, where they found 1 of 3 clear fits."
- "The model alone also missed: Haiku said 'no' to 3 relevant tenders that keywords caught. So we use both, and screening can only add."
- "Haiku screens only the day's new titles: 430 titles for $0.01 on 2 December. If a day is missed, the next run screens everything since the last complete run; on a first run it screens them all."

**4. Specs from titles only, said plainly.**
- "The tenders that matter sit behind supplier logins, as you said. For Korea, 0 of 82 GO and REVIEW tenders had full documents on 2 December, and the report says so."
- "ALIO shows an attachment list, but 325 of its 331 files sit on the buyers' portals, none of them cleared. We list each file's name and address and open none."
- "Extraction itself is built and tested on full-text sources. We show it as a test, not as live data."
  - **Show:** `examples/uk-requirements-test/report.md`, a full run on 50 real UK electrical notices (Find a Tender, Open Government Licence).
  - "Against 233 key requirements marked by a separate labeller, 88% reached the card and 75% were under the right field. Every quote shown is checked word for word against the notice."
  - "On the first test set, a second Claude pass checked the English of 152 items and flagged 23. We read those 23 by hand: none stated anything false. The other 129 were not read by a person."
  - "About 1 in 8 key requirements is still missed, so the card always links the full notice."
  - Details and limits: `docs/04-requirements-test.md`.

## 7:30–10:30 · Things we found on real data (the honest part)
Show `docs/decision-log.md`, entries 17, 21, 23, 26, 47 and 57. Tell five short stories, then name one limit:

**"GIS"**
- On the first live run it caused 24 selections and none was GO: the university DGIST, geographic information systems, and 170 kV GIS.
- Whole-word matching and an ignore rule took the run from 95 to 74 assessments with GO unchanged. The ignore rule was later replaced by the general questions (entry 47): Claude now decides those 12 GIS titles correctly by itself.

**The meter-reading computers rated GO**
- Our own definition, "power metering", let handheld meter readers through.
- Meters now have their own category and go to REVIEW.

**Korean SME-only products**
- Distribution boards, enclosed switchboards and motor control panels are designated SME-only until 2027-12-31, binding on KEPCO and other public institutions.
- A global manufacturer probably cannot bid on these. When the rule was added, 6 of 22 GOs on the 30 November data became REVIEW, with the reason and the law cited in `config/bidder_rules.toml`.
- Load-break switches are not on the list and stay GO.
- **Ask them:** "Does your client sell in Korea through a local SME partner? If so, those boards are real opportunities through the partner."

**"(일반)" read as a restriction**
- In the first Docker run, Claude listed "(일반)", which means open to all, as a limit on who may bid, so 6 lots went to REVIEW.
- The question now asks only for limits and names the Korean markers. On 35 real titles, (일반) was GO 17 of 17 and (지역) was REVIEW 16 of 16.
- It went to REVIEW, not NO-GO, so nothing was lost; a person would have seen the reason.

**From patches to general questions** (entry 47)
- "Those fixes worked, but each was a word list for one dataset: Korean words for GIS software, 감리 for supervision, a hint about (일반). They would not help with a Japanese source."
- "We replaced them with general questions, such as 'does this contract buy any equipment? quote it', and tested both versions on 165 labelled tenders from Korea and Taiwan, including a month neither version had seen."
- "The general version caught the same 26 of 26 clear fits, gave one more correct GO and one less false REVIEW, and needed no word lists."

**A limit we kept on purpose** (entry 57)
- NO-GO for "excluded equipment" rests on Claude's category for each item. A quote proves the words are in the title, not that the category is right.
- On 2 December, 13 of 32 NO-GOs rested on "other equipment" alone. Most were right: a crane, portable test kits, aviation lights. A contactor, a current indicator and a substation diagnosis system were among them too.
- "Sending all 13 to REVIEW would make the list noisier every day. We kept the NO-GO table short and readable instead. Do you agree, or should these be REVIEW?"

**Say:** "Each fix came from reading real output, and each has a test."

## 10:30–12:30 · Sources and the law
**Say:**
- "We used only sources whose terms allow automated use: ALIO, which lists the bids of Korean public institutions such as KEPCO and Korail (not the national KONEPS system), and Hong Kong's GLD feed. Hong Kong had no matching tenders this week."
- "**Taiwan:** the procurement portal forbids putting its content into a retrieval system without consent. We drafted the consent request for the customer to send (`docs/drafts/pcc-consent-request.md`). Taiwan's open-data tender files are two months late, so we used them as a test set."
- "**Hong Kong e-Tendering System:** foreign suppliers may register, but the terms limit use to preparing tenders. The account belongs to the customer."
- "**In production,** the customer's supplier logins feed the same collection step. Assessment does not change."

## 12:30–14:00 · Will it rerun without us?
**Show:**
- the exit codes in the README: 0 complete, 2 incomplete with the reason, 1 could not start
- `agent.json`

**Say:**
- "Every request to Claude and its reply is in `claude.jsonl`. Spending stops at $5."
- "**Without a key,** `--claude-files` runs the whole pipeline and saves each request as a file. We replayed real Sonnet answers through it with new rules, at no cost."

**Be honest:** "Claude's answers vary a little between runs. In a repeat test, 13 of 179 assessments changed result. That is why decisions are made by code from checked quotes, and why every REVIEW states its reason."

## 14:00–15:00 · How to measure it, and next steps
**Measures** (from `docs/01-approach.md`):
- missed tenders, from a weekly sample of unselected titles
- noise, as the share of GO and REVIEW the account manager rejects (from `approvals.jsonl`)
- facts shown without a quote found in the source (the check makes this zero; a person spot-checks the reading)
- the exit code
- tenders with full documents against titles only

**Next:**
- the customer's portal accounts, for specifications
- a month of approvals, to check the fit classes against the account manager's choices

**Roadmap after delivery** (from our own code review, `docs/review-2026-12-01.md`; say it as one slide, not a list to read out):
- **Store runs in SQLite** (Python's standard library), with tables for notices, assessments, runs and approvals. It unlocks the next three items and is about a day of work.
  - Reuse yesterday's assessment when the notice, instructions and model are unchanged: lower cost, and no answer changing from one day to the next.
  - Approvals that carry over to the next day's run, and "changed since yesterday" on each card.
- **A scheduler with an alert** on any non-zero exit code: a cron job, a systemd timer or a scheduled CI job.
- **An approval channel the account manager already uses** instead of the command line: a shared sheet, a ticket per tender, or a small web form with login.
- **A better report:** HTML or a spreadsheet, and a daily digest of new and changed tenders.
- **Cheaper Claude calls:** the Message Batches API at half price, if a same-day report can wait up to a day (it cannot use our model fallback); prompt caching for the fixed instructions; real costs from the Usage API instead of estimates.
- **Standard libraries for the plumbing:** `httpx` and `tenacity` for downloads, `protego` for robots.txt (with our strict AI-crawler rule kept on top), `pydantic` for settings, the `logging` module with JSON output, and `zoneinfo` with `holidays` before any country with daylight saving time is added.
- **Document lookups** stay while they give the attachment list and the titles-only count. They can be switched off until a buyer portal is cleared.
- **The quote check** proves the quoted words are in the source, not that Claude read them right. A stricter rule, such as an equipment quote having to contain a search term, would stop screening from ever finding a GO, so the limit is stated instead of hidden.
- **Korean specifications, first:** the official PPS (조달청) bid-notice API on data.go.kr is free, lists "이용허락범위 제한 없음" (no usage restrictions) and returns links to the specification attachments. Before building it: a data.go.kr key (sign-up may need Korean identity verification), a test that it answers from outside Korea, and a reading of the g2b terms (조달청고시 제2026-28호) for the attachment downloads.
  - We checked Apify on 2 December: every Korean actor wraps this same API (1–2 users each, no ratings), and every Japanese actor reads kkj.go.jp, whose robots.txt disallows all crawlers. Neither is used.
- **Brittle points, said openly:** ALIO's download and its undocumented detail requests can change without notice. A daily format check with an alert is the mitigation.

---

## Hard questions: short answers
**"Why not an autonomous agent with tools?"**
- The steps are fixed and must give the same result every day.
- The model is used where language is the problem: what is bought, and what a voltage describes.
- Plain code is cheaper to run, easier to audit, and can't wander off-task.

**"Your GOs look the same."**
- 24 of the 27 GOs in the final 2 December run are KEPCO tenders, 16 of them lots of one load-break switch buy, with different models and quantities, each biddable.
- Lots of one buy now share one card, with a row per lot and its own ID: the 16-lot load-break switch buy is one card. Nothing is hidden, and each lot is approved on its own.
- Each KEPCO card carries the eligibility note: KEPCO is reported to accept only pre-registered suppliers. **Ask them:** is the client registered with KEPCO?

**"Is the English invented?"**
- English values are Claude's wording, and every number in them is checked against the quote.
- The original-language quote is always beside them.
- Translated titles are labelled "not evidence".

**"Why is so little NO-GO?"**
- Your rule: NO-GO only if bidding has closed or nothing in scope is bought.
- Everything uncertain is REVIEW, with its reason, in groups that can be skimmed.

**"Why Haiku for screening and not Sonnet?"**
- On the same 3,157 titles, both found the same 4 of 8 clear fits that keywords missed. Haiku cost $0.10 against $0.99.
- Assessment stays on Sonnet.

**"What does a day cost?"**
- $0.46 on 2 December, in Docker: 123 Claude requests (9 Haiku, 114 Sonnet), 18 minutes. The fixed instructions are cached, so an assessment costs about $0.004.
- A tender with full notice text costs about $0.01 more for requirement extraction (`docs/04-requirements-test.md`).
- The spending limit is $5.

**"What if ALIO changes its format?"**
- The reader rejects records it cannot parse and lists them.
- If the source fails, the run exits with code 2 and says which source is missing. It never reports "no tenders" by mistake.

**"Japan? China?"**
- Japan's procurement portal sends even its robots.txt to a login page, and its old procurement API was merged into the portal.
- The SME Agency's tender portal (kkj.go.jp) has an API in the government catalogue, but its robots.txt disallows all crawlers. We follow robots.txt, so it is a question for the customer, not something we work around. Apify's Japanese tender tools all read that host.
- Mainland China blocked our requests.
- Both are listed in `docs/sources.md` with what was tried.

**"Your fit score is only 0 to 3. Why not a number like 87?"**
- A finer number would need weights that nobody has validated; ours were made up, so we removed them.
- The class comes straight from checked facts: in scope, how it is bought, and any doubt. Every card says which.
- Within a class, tenders are ordered by closing date, soonest first: that is what the account manager acts on.
- Approvals in `approvals.jsonl` will show whether the account manager accepts "possible" tenders; that is the evidence to refine it with.
