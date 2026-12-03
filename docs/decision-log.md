# Decision log

The project lead approved every decision below before it was built. Facts about the sources are in `docs/sources.md`. Our questions to MING Labs are in `docs/questions-for-ming.md`; their answers, which refer to the question numbers, are in `docs/answers for question.txt` and `docs/answers-round-2.txt`.

**Evidence** names a folder under `runs/`. These folders are Git-ignored because they hold downloaded data; they are kept locally and are available on request. Superseded decisions are marked, not deleted.

## 27 November: shape and rules

**1. Stack: a Python command-line program in Docker, writing a Markdown and JSON report.**
- **Why:** the steps are fixed and must be reproducible. A daily batch run is simpler and easier to check than a web service or an agent framework.
- **Replaces:** an earlier FastAPI plan.

**2. Strict source rule.** A source is used only if:
- its terms allow automated use;
- it does not block AI crawlers.

An official open-data feed under an open licence counts as allowing automated use. Anything unclear is excluded and listed for review.
- **Why:** the brief says to respect paywalls, logins and AI opt-outs, and one bad source would fail the "public sources only" condition.
- **Evidence:** `docs/sources.md`, "Rule applied".

**3. Pipeline: code collects and selects; Claude extracts with exact quotes; code checks and decides; a person approves.**
- **Why:** "invents nothing". A model that decides can fill gaps; a model that must quote can be checked.

**4. Doubt is never NO-GO.**
- A notice with too little information is REVIEW, "not enough information".
- NO-GO needs a checked reason that nothing in scope is bought.
- **Why:** "Missing one tender costs more than reading ten."

**5. Protection relays and substation automation are out of scope.**
- **Why:** they are not switchgear, distribution boards or power monitoring.

## 28 November: sources and selection

**6. Sources: Korea's ALIO bid list (KR-5) and Hong Kong's GLD tender feed (HK-1).**
- ALIO's undocumented detail requests are used only for selected tenders, with a 1-second pause between requests.
- **Why:** the only checked sources with open, usable terms. Japan, Taiwan's portal, mainland China and Mongolia were excluded or blocked.
- **Evidence:** `alio-check-20261128`, `docs/sources.md` KR-5 and KR-6.

**7. Selection by search terms in the title or description, in fixed order:** new before carried over, then core terms before broader ones.
- A notice closing on the run date with no closing time, or with no closing date, is listed for a manual check. It is never dropped.
- **Why:** dates decide what is open, so they are handled by code, not by a model.

## 29 November: assessment and scope

**8. Claude answers questions; code scores.** This was chosen over Claude giving the score itself.
- **Why:** in the repeat test, code scoring changed no scores and answered all 6 probes correctly.
- **Evidence:** `score-test-20261129`, `score-test-v2-20261129`.
- **Superseded in part by 25:** the points were later removed.

**9. Model and limits:**
- Model: Claude Sonnet 5.5, effort medium.
- API key: read from the environment only.
- Spending limit: requests stop at $5 per run. **Removed by 58.**

**10. Scope from MING's answers.**
- Low voltage is up to 1 kV; medium voltage is above 1 kV, up to 52 kV.
- Load-break switches are in scope.
- Spare parts and kits are flagged, not rejected.
- Supply through a contractor is its own REVIEW group.
- NO-GO only when bidding has closed or nothing in scope is bought.
- **Source:** `docs/answers-round-2.txt`, item 4.

**11. Buyer documents are opened only from buyer portals marked cleared. None is cleared yet.**
- KEPCO timed out.
- Korail publishes no rules file.
- LH's terms were not found.
- Hong Kong's e-Tender Box is restricted.
- Requirements a source does not show are reported as "not in source", and the report counts tenders with full documents and titles only, as MING asked.
- **Evidence:** `alio-detail-check-20261129`, `buyer-site-check-20261129`.

## 30 November: tests on real data

**12. A stated bidder restriction makes the tender REVIEW, never GO. The reason names the restriction and quotes it.**
- **Why:** the account manager must see who may bid before acting.

**13. Every match is assessed. The brief's "20 tenders" is treated as a minimum, not a cap.**
- **Why:** a cap drops tenders silently. The report's order handles the reading load.
- MING has not answered this question; it is defended in the walkthrough.

**14. Approval is recorded with `approve <run> <ID> --by --decision`.** Each decision is saved with the report's SHA-256, so it shows exactly what the person saw.

**15. One quote check everywhere.** Quotes may differ from the source only in spacing and character width. Numbers and dates must be written as in the source.
- Bid deadline and bid security became their own requirement fields.
- **Why:** correct answers were rejected because of non-breaking spaces, and converted numbers (350萬 → 3.5 million) could not be checked.
- **Evidence:** `dataset-test-20261130`: 28 of 28 expected fields found on real Taiwan notices.

**16. Selection: keywords only (later superseded by 19).**
- **Why:** Sonnet screening cost about $1 per run, and it made the compare run take 49 minutes (most of that went on assessing the extra tenders it flagged).
- **Evidence:** `compare-20261130`, `screen-test-v2-20261130`.

**17. Keyword false hits removed.** *(The GIS ignore rule was superseded by 47; whole-word matching stays.)*
- Capital-letter terms (GIS, MCC) match only as whole words.
- GIS is ignored for mapping or software, or when every stated voltage is above 52 kV.
- MCCB was added so moulded-case breakers stay selected.
- **Why:** on the live run, "GIS" caused 24 selections and none was GO: DGIST, geographic information systems, and 170 kV GIS.
- **Evidence:** `20261130T155627625067Z`; the effect was 95 → 74 assessments with GO unchanged.

**18. Taiwan's live procurement portal is not used.**
- Its security statement forbids putting its content in a "retrieval system" without PCC's consent.
- A consent request is drafted in `docs/drafts/pcc-consent-request.md`.
- PCC's open-data tender files (Open Government Data License, two months late, titles only) are used as a test dataset.
- **Evidence:** `pcc-dataset-20261130`.

**19. Screening with Claude Haiku on the day's new titles only. Keywords plus screening is the default (`--selection screened`). Sonnet still assesses.**
- **Why:**
  - On the same 3,157 titles, Haiku found the same 4 of 8 clear fits that keywords missed as Sonnet did, for $0.10 instead of $0.99.
  - Keywords stay as a free safety net, because Haiku said "no" to 3 relevant tenders that keywords caught.
- **Evidence:** `screen-test-haiku-20261130`. Live, screening cost $0.01, and it found `분전함` distribution boxes that keywords missed (`20261130T190823406455Z`).

**20. Stricter screening instructions.** "Unsure" is allowed only when the text names electrical equipment or electrical work.
- **Why:** it cut Taiwan screening flags from 26 to 19 without losing a labelled tender. In Korea, flags fell from 144 to 135 and clear fits caught rose from 4 to 6.
- **Evidence:** `screen-test-strict-alio-20261130`, `screen-test-strict-pcc-20261130`.

**21. Assessment fixes found on real data:**
- **Electricity meters have their own category and go to REVIEW.** Handheld meter-reading computers had been rated GO as "power monitoring".
- **A works contract is never "service only"; code enforces it.** A pumping station "including mechanical and electrical equipment" had been NO-GO.
- **A last REVIEW group, "No in-scope equipment named",** so real doubts come first.
- **Evidence:** `pcc-dataset-20261130`.

**22. New search terms from misses:** 분전함 in Korean; 配電設備 and 電力設備 in Chinese.
- **Why:** on the Taiwan set, keywords alone went from finding 1 of 3 clear fits to 3 of 3.

**23. Korean SME-only products.**
- Distribution boards, enclosed switchboards, motor control panels and monitoring devices are designated SME-only until 2027-12-31 (중소벤처기업부고시 제2025-96호, binding on public institutions).
- Such tenders, and titles with an SME marker, get a REVIEW reason that quotes the word found. *(The SME marker list was superseded by 47: the general "who may bid?" question reads the markers; the law list stays.)*
- The report also notes KEPCO's reported supplier registration.
- **Why:** a global manufacturer probably cannot bid on these. On the live data, 6 of 22 GOs moved to REVIEW, and the load-break switch GOs stayed GO.
- **Evidence:** `config/bidder_rules.toml` (with the official links), `replay-20261130`.

**24. A test mode without an API key (`--claude-files`).** Requests and answers are saved as files, and reports name the model as "answered from files".
- **Why:** it lets the whole pipeline be tested, including inside Docker, at no cost. Saved real answers can also be replayed with new rules.
- **Evidence:** `agent-files-test-20261130` (exit code 0), `replay-20261130`.

## 1 December: fit as a class, fixes from the live run, Docker

**25. The fit score is a class decided by code, not points.**
- The classes:
  - 3 strong: in-scope equipment, bought directly, no doubt (every GO);
  - 2 possible: possibly in scope, through a contractor, a part or kit, or a restriction;
  - 1 weak: no in-scope equipment named;
  - 0 none: NO-GO;
  - not rated: Claude could not assess it.
- **Why:**
  - MING's answers ask only for classification: NO-GO only if closed or nothing in scope, and contractor supply as its own type.
  - The task sheet asks for "a fit score" without defining it.
  - Our points (55 + 35 and so on) were this project's invention, and no salesperson had checked them.
  - A class from checked facts answers "fit score" without made-up weights.
- **Removed:** the `[points]` table in `config/assessment.toml`.

**26. "(일반)" is not a bidder limit.** *(The Korean hint was superseded by 47's general wording.)* The requirement kind is now `bidder_limit`: Claude lists only limits on who may bid. In Korean titles, (일반) means open to all bidders, and (지역) means a regional limit.
- **Why:** in the Docker live run, 6 lots marked (일반) went to REVIEW as "restricted".
- **Evidence:** `bidder-limit-check-20261201`, two runs on 35 real titles: (일반) 17 of 17 GO with no limit reason; (지역) 16 of 16 REVIEW with the regional reason.

**27. A product search term blocks a NO-GO that rests only on "excluded equipment".** The tender goes to REVIEW (fit 2, "Other doubts"). The reason names the term and keeps every other doubt, such as a regional limit. **Widened by 36** to every exclusion.
- **Why:** NO-GO must never be a doubt. A title containing `배전반` that Claude labels "protection panel" could still be a board.
- **Evidence:** `local-check-20261201` (`보호배전반_저주파계전기용`).

**28. Claude's English beside each quote is labelled "English by Claude, not evidence".** Only the original-language quote is evidence.

**29. Source downloads are retried 3 times, after 10, 30 and 60 seconds,** only for network errors and HTTP 500, 502, 503 and 504. After that the run stops with exit code 2 and names the source.
- **Why:** one passing outage should not leave a day without a report.

**30. Screening covers every open title without a search term when the output folder has no earlier complete screened run; after that, only the day's new titles.**
- **Why:** on a new machine, or for MING's first run, "new titles only" would skip tenders carried over from earlier days.
- **Evidence:** `local-check-20261201`: the first run screened all 3; the second run in the same folder screened only new titles.

**31. Local tests use `--claude-files`, with a stand-in agent writing the answers; the API key is used only inside Docker.**
- **Why:** to save cost and keep paid runs for the image MING will run.
- **Evidence:** `local-check-20261201`: 10 real ALIO titles; every expected result was checked.

**32. ALIO's attachments are not opened, and no attachment host is cleared, ALIO included.** The quick-view button (`바로보기`) is not used either.
- ALIO lists 331 attachment files for 73 of the 74 tenders it was asked about. 325 are on buyers' portals, which are not cleared. 5 are on ALIO, but they are the buyers' documents, and ALIO's free-use line covers only works ALIO fully owns.
- The quick view sends the buyer's file to a third-party viewer with ALIO's API key. It is a side route to the same files.
- The report lists each file's name and address, and for ALIO-hosted files builds the ALIO address from the file number. Nothing is opened. A "no attachment" placeholder is no longer listed as a document.
- **Why:** respect logins and terms; the rights in these files are the buyers'.
- **Evidence:** `docs/sources.md`, "ALIO's attachment section, 2026-12-01"; `alio-attachment-check-20261201`.

**33. First Docker live run with the key.** Exit code 0: 10,702 records read, 2,603 open, 86 assessed, GO 21, REVIEW 56, NO-GO 9. 93 Claude requests, $0.75, 17 minutes. Every REVIEW has a reason.
- On Linux the container runs with `--user "$(id -u):$(id -g)"`, so it can write to the mounted `runs` folder.
- **Evidence:** `20261201T145918491771Z`. Decisions 27 (other reasons kept) and 32 were made after this run, and the run's report predates them.

**34. No ranking within a fit class.** Inside each result and class, tenders are ordered by closing date, soonest first.
- **Why:** a finer rank would need weights again, the kind removed in 25. The closing date is what the account manager acts on. The real reading load is repeated KEPCO lots (20 of 21 GOs on 1 December), and grouping lots is the next change for that.
- Approvals in `approvals.jsonl` will show whether a finer order is needed.

## 1 December: fixes from the code review

The review is in `docs/review-2026-12-01.md`. The project lead approved these items on 1 December. They were checked by replaying the live run's saved Claude answers through file mode, with no network (`replay-20261201`): GO 19, REVIEW 61, NO-GO 6, against 21, 56 and 9 in the live run.

**35. Small corrections.**
- Voltages written with thousands separators (`22,900V`) are read correctly (review A6).
- `claude-searchbot` and `oai-searchbot` were added to the AI crawler names (C2).
- Document lookups retry once after 10 seconds on a network or server error; up to 77 lookups a day, so longer waits would add up (B6).
- The README says that settings are built into the image, so the image must be rebuilt after an edit, and that the $5 limit is per run, with no daily cap (B7, B8).
- The approvals text says what is true: entries are appended, never rewritten by the program, but the file is plain text; approving a NO-GO is how a person overrules it (B2).

**36. With a core search term, any exclusion gives REVIEW, not NO-GO (review A4).** Claude's "service" or "above 52 kV" reading can be wrong when a title names a board and also a substation voltage.
- **Cost, seen in the replay:** 3 correct NO-GOs became REVIEW: two supervision services (`책임감리용역`) and one 154 kV protection panel. Accepted: doubt is never NO-GO.

**37. Stable tender IDs (review B1).** The ID is a hash of the title, buyer and closing date, so it is the same on the next day's run. Row numbers moved for 4,299 notices between 30 November and 1 December; reference codes such as `E012608395` repeat across lots. Title, buyer and closing date were unique among the 2,614 open notices of the live run.

**38. Screening covers every title posted since the last complete screened run (review B4).** A missed or failed day no longer loses titles. A run that ended incomplete does not count. Replaces the "new titles only" rule of 30.

**39. Too little time to bid is REVIEW (review A2).** Each card shows the days left. A tender closing in fewer than 3 days (`config/assessment.toml`, `[lead_time]`) gets the reason "closes in N days; check that a bid can be prepared in time". It never turns a NO-GO into REVIEW. In the replay, 2 GOs became REVIEW (1 and 2 days left).

**40. GIS is GO only with a stated voltage (review A3).** *(Superseded by 47.)* GIS is common at 154 kV and above, so a GIS title with no stated voltage is REVIEW. Other in-scope equipment does not need one. The fit 3 label now reads "no doubt found in the text", not "no doubt".

**41. KEPCO's reported supplier registration is an eligibility line on each KEPCO card, not a REVIEW reason (review A1).** The only source is a newspaper report, while the SME rule (23) is law. Making it a reason would have moved 20 of 21 GOs to REVIEW. MING should be asked whether the client is registered with KEPCO.

**42. A supervision service stays NO-GO even with a product search term.** *(The 감리 word list was superseded by 47's "is any equipment bought?" question.)* The exception to 36: a service whose checked quote contains `감리` (supervision) buys no equipment. The word list is `[guard] firm_service_words` in `config/assessment.toml`. Other services with a product term stay REVIEW.
- **Evidence:** `replay-20261201`: three `책임감리 용역` tenders are NO-GO again, citing `감리`.

**43. Lots of one buy share one card, and each card says whether the tender is new (review B5).**
- **The rule:** the same source, buyer, closing date, result, fit and reasons (compared without Claude's English), and the same title once the reference code, model codes and quantities are removed. A title without Korean, Chinese or Japanese words is never grouped.
- Every lot keeps its own row with its ID, original title and source link, and its own entry in `report.json`, with `lot_group` naming the first lot. Nothing is hidden.
- "New" means posted since the previous weekday; otherwise "carried over". "Changed since yesterday" needs stored runs (roadmap, D1).
- **Evidence:** `replay-20261201`: the two 16-lot KEPCO load-break switch buys, (일반) and (지역), each became one card. The 78 GO and REVIEW tenders fit on 47 cards, and the report has 1,122 lines, against 1,656 for the live run.

**44. The code is grouped by step and tidied, with its behaviour unchanged.**
- Modules moved into folders named after the steps (`collect`, `selection`, `assess`, `decide`, `output`, `core`). Long functions were split into named parts: the command line, the run, and the report's sections. Each file and function says in plain words what it does.
- Unused fields were removed: `LinkKind.SEARCH`, `Item.origin`, `ScreeningRun.instructions_version`, three `Reply` fields and `Assessment.kilovolts`.
- **Proof that nothing else changed:** the live run's saved answers were replayed through file mode before and after each change, with no network. The report and the JSON came out identical, apart from the one intended addition below.
- The only intended change: the cost line now says when the prices behind the estimate were checked (`prices_checked` in `config/model.toml`, until then loaded but never shown).
- **Evidence:** `golden-20261201` (local); 380 tests; the Docker smoke test.

**45. Final Docker live run with the key, with every change up to 43.** Exit code 0: 11,183 records read, 2,655 open, 93 assessed (20 of them flagged by screening 390 new titles), GO 22, REVIEW 63, NO-GO 8. 101 Claude requests (8 Haiku, 93 Sonnet), $0.80, 17 minutes. Every REVIEW has a reason.
- 85 GO and REVIEW tenders on 54 cards; the 16-lot load-break switch buy is one GO card. 0 had full documents.
- The new rules at work: 3 tenders closing in under 3 days, 3 GIS titles with no voltage, 2 kept from NO-GO by a product search term, 10 SME reasons.
- **Evidence:** `20261201T162018727290Z`. The code tidy of 44 came after this run and changed no output except the price-check date.

## 1 December: model-first, measured

**46. Prompt caching.** The fixed instructions are sent as a cached block, so every request after the first reads them at about 5% of the Sonnet input price. Answers do not change. `agent.json` reports `cache_creation_input_tokens` and `cache_read_input_tokens` as proof.
- **Evidence:** the evaluation runs below read 214,000 to 221,000 instruction tokens from the cache against 4,000 to 7,000 written.

**47. General questions replace the dataset patches.** The model reads; the code keeps only general guards (quotes, the decision table, law as data).
- **Removed:** the GIS ignore rule (17), the GIS voltage rule (40), the 감리 word list (42), the Korean (일반)/(지역) hints (26) and the Korean SME marker list (23).
- **Added:** the question "Does this contract buy any equipment? yes, no or unclear, with a quote". A quoted "no" is the one firm NO-GO for "nothing is bought". The "who may bid?" definition says that words naming the type of competition, or saying the tender is open, are not a limit; that an SME-only competition is a company-size limit; and that every abbreviated tag in a title is read as its full procurement term.
- **Also:** the quote check tolerates layout differences in Chinese, Japanese and Korean text and dash variants, with letters and digits still exact; the number rule applies only to quantities and model codes.
- **Why:** each patch fitted one dataset and would not help with a new source or language.
- **Evidence:**
  - `variant-test-20261201`: on Korea, the general version decided all 12 GIS titles the ignore rule had dropped correctly by itself (10 above 52 kV, 2 GIS databases, 1 crane), and the supervision contract by the new question. On Taiwan August, a month neither version was tuned on, both found the same GOs.
  - `eval-20261201`: 165 tenders from Korea and Taiwan (September and the held-out August), labelled blind by a stand-in agent; **the labels are not yet confirmed by a person**. Both versions caught 26 of 26 fit and 26 of 28 possible tenders, with no wrong NO-GO. The general version had one more correct GO, one less false REVIEW and no wrongly rejected answer (the current version rejected `第一期` = "Phase 1").
  - The SME probe (`tests/fixtures/sme-probe`, 22 real titles): with the final wording, 10 of 10 SME-only tags read as limits, `중기간 제한 완화` (restriction relaxed) not a limit, 5 of 5 (일반) not limits, 3 of 3 (지역) limits, and 2 SME names not limits. **These answers come from the stand-in agent; the same probe on Claude Sonnet is still to run.**

**48. Approaches are tested in file mode with a stand-in agent; Docker and the API only on the project lead's word.** A stand-in's answers show whether a wording is clear; they are not Sonnet's answers, so a wording is confirmed on Sonnet before release.

**49. Screening stays on new titles.** Screening every title daily would make Sonnet assess the same carried-over flagged tenders every day, about $1 more a day, until assessments are stored and reused (roadmap, D1). The rule is general: titles posted since the last complete screened run.

## 1 December: dataset check of the full-text requirements

**50. Four fixes and one new field, from a check on three new datasets.** Datasets: Taiwan port agency notices (full text), UK Find a Tender (full text) and Taiwan PCC July (titles only). Results are in `runs/dataset-check-20261201/RESULTS.md`; the labels were written blind.
- **Other equipment** (air conditioning, tools) now counts as outside the scope when Claude quotes that the contract buys equipment. Before, it never ruled a tender out, and most of the false REVIEWs and pass-to-pass flips came from it.
- **Not required:** extraction now lists stated non-requirements, such as "no bid bond". Before, one pass listed them and the other did not, so bid security was found in 4 of 9 notices in one pass and 9 of 9 in the other.
- **The Korean (일반)/(지역) hint** left in the extraction prompt is replaced by the general wording used in the assessment (47).
- **The reason "an answer's quote is not in the notice"** also covered failed number checks. It now reads "an answer did not pass the check against the notice and was ignored".
- **New field `other_information`:** anything else a bidder should know that fits no field, such as the award method, a site visit or payment terms. It is quote-checked like every field. Cards show it under "Other information found" only when there is some.
- **Lot numbers:** both prompts now say to use no number that is not in the quote. That alone did not fix it on Sonnet: Claude still added lot numbers, converted 350萬 into "3.5 million" and joined numbers from two places, and the number check dropped those true facts (12 of 152 items, including the 132 to 400 kV ratings).
- **So a requirement whose quote checks out is now always kept.** If Claude's English has a number that is not in the quote, only the quote is shown, with "English not shown: it had numbers not in the quote". Every number shown is still in the source. On the same Sonnet answers, re-checked: 0 rejected, 12 kept with only the quote, key requirements found 82 of 99 (was 78), rated voltage 5 of 5 (was 2).
- **Evidence:** a real Sonnet 5.5 run on the 22 full-text notices on 1 December cost $0.19 (`spec-api/`). It found 78 of 99 key requirements and bid security 9 of 9, and produced 37 other-information items. An end-to-end uk-fts run cost $0.08 (`e2e-api/`).

**51. The extraction prompt has its own short section on numbers in the value.** It has one rule for each kind of added number seen: a lot number taken from elsewhere, a converted unit or date, and numbers from two sentences joined into one value. It ends with a check of each value against its quote before answering. The examples are made up, not taken from the test notices.
- **Evidence:** real Sonnet 5.5, the 22 full-text notices (`runs/dataset-check-20261201/prompt-test/`, about $0.19 a run).
  - English hidden for added numbers: 9 to 12 per run (6 to 7%) with the earlier wording, and 5 (3.2%) in two runs of this one.
  - Key requirements found: 80 to 83 of 99 with the earlier wording, and 79 to 82 with this one.
- **A stricter version did no better** (7 hidden; "the value says only what its own quote says"). What is left is Claude summing up two sentences under a short quote. Better wording does not remove that. The code rule of decision 50 keeps those facts, with only their quote shown.
- **A second quote per item was tried and not adopted** (2 December). The schema gained an optional `second_quote`, and the number check accepted a number found in either quote.
  - Claude used it on 8 items in one run and on none in the other.
  - It used it only where the English already passed the check, for example to name the lot a voltage belongs to. On the items it was meant to fix, it never gave the second quote that holds the missing number.
  - English hidden: 6 and 6, against 5 and 5 with this wording. Key requirements found: 77 and 75 of 99, against 82 and 79.
  - The schema stays at one quote per item (`prompt-test/v4a`, `v4b`, $0.36).

**52. No second Claude pass to check each requirement. Two field definitions are sharper instead.** (2 December)
- **What was tried:** a verifier, Sonnet 5.5 with the full text, judged each item whose English is shown. It could only take away: hide English, or flag a field.
- **Evidence** (`runs/dataset-check-20261201/verify-test/`, two runs, $0.29), read by hand:
  - Of 152 items, 23 were flagged (15%), and the two runs flag 19 to 20 of the same items.
  - English that states something false: none.
  - Most "partly" flags were true facts from another line, which the verifier's own rules allow.
  - Real problems: 2 field errors and 3 small omissions.
  - Hiding on its flags would have hidden about 18 correct English values. It costs about 80% of the extraction again.
- **The change:** the two real errors were fixed in the extraction prompt.
  - bid_security is what is given with the bid, and a performance guarantee (履約保證金) is other_information.
  - A document that proves who the bidder is, such as a membership certificate (會員證), is bidder_qualification, not certification.
- **Test** (`prompt-test/v5`, one run, $0.19):
  - All 4 performance guarantees moved to other_information, and the membership certificate moved to bidder_qualification.
  - English hidden for added numbers: 4 (2.6%).
- **The labels were corrected for the same error.** The blind labeller had filed the 4 performance guarantees as bid_security. The original file is kept, and the corrected copy is `labels/expected-requirements-corrected.json`.
  - Key requirements found against the corrected labels: 80 of 99, against 79 and 76 for the earlier wording.
- **What stays a known limit:** a quote that is real but read the wrong way. The card always shows the quote next to the English, and a person approves before anything reaches a buyer.

## 2 December: a second test set, and long notices read in parts

**53. A full text longer than 4,000 characters is sent to Claude in parts of up to 3,000 characters, and the items of all parts are merged.** Chosen by the project lead.
- **Why:** on a new set of 50 UK electrical notices, Claude dropped items from lists when it read a long notice in one request. In notices over 4,000 characters it found 29% of key requirements nowhere: value bands, the regions of each lot, county lists, and a standard deep in a paragraph. In shorter notices the figure was 11–14%.
- **How:**
  - Cuts fall after a line break, otherwise after a sentence end, otherwise after a space. The parts join back to exactly the text.
  - Each part is sent with the tender title and "part k of n", and its quotes are checked against that part.
  - If any part fails, the notice is not extracted, so a partial list never looks complete.
  - The merge keeps one item per field and fact: one quote inside the other, or the same checked English. It keeps the longer quote, and checked English wins over none. English taken from the shorter quote stays checked, because that quote lies inside the longer one.
  - A text that is not split is sent exactly as before.
  - The 60,000-character cap stays.
  - The settings are in `config/model.toml` under `[requirements]`.
- **Evidence** (`runs/dataset-check-20261202/`, real Sonnet 5.5, blind labels by a separate subagent):
  - On the 13 long notices, the key requirements found in the right field rose from 57–58% (2 runs whole) to 74–76% (2 runs split). Those found nowhere fell from 29% to 13–15%.
  - The built version, run on all 50 notices: key requirements found in the right field 75% (68% before), and on the card under any field 88% (81% before). English hidden for added numbers: 2.7%.
  - Cost $0.52 against $0.40 for the 50 notices. The long notices cost about 1.8 times as much.
- **Cost on the card:** long notices show about 16 items instead of 9. The merge removes about 60% of the repeated facts. The rest quote different places in the text, for example the same sentence under two lots.
- **What the test set showed about the source:** UK notice texts almost never state ratings. Only 7 of 108 electrical tender notices do; the specifications are in the tender documents. Rating fields there are empty because the source text has none.

## 2 December: preparing the delivery

**54. The report counts tenders with notice text apart from tenders with titles only.** Found while preparing the UK example report.
- **Why:** on a full-text source, the report said "15 had titles only" and headed each card's requirements "from the title", although Claude had read the notice text. Both were wrong, and MING asked for exactly this count.
- **How:**
  - Document coverage now reads "full documents", "the notice text but no documents" and "titles only". The JSON has a new count, `notice_text_only`.
  - A card with notice text heads its first block "from the title and notice text", and its technical line points to the requirements from the notice text.
  - A title-only report, such as every ALIO run, is worded exactly as before.
- **Evidence:** `examples/uk-requirements-test/report.md`; a test in `tests/test_report.py`.

**55. In the assessment, English with a number that is not in its quote is withheld for every requirement kind.** Chosen by the project lead.
- **Why:** the assessment checked numbers only for quantity and model codes. On the UK example, 5 of 47 other items had English that added a number, for example "Royal Glamorgan Hospital (Lot 2)" from the quote "Royal Glamorgan Hospital", and "split into 12 lots" from "The framework will be split into the following lots:". They are probably true, but the quote shown does not prove them. On the 1 December ALIO run, 0 of 214 had this.
- **How:** the same rule as requirement extraction (decision 50). The quote is kept and shown with "English not shown: it had numbers not in the quote". Quantity and model codes are still rejected, as before.
- **Evidence:** `examples/uk-requirements-test/`; a test in `tests/test_assessment.py`.

**56. The requirement test is shown to MING as a labelled test, not as live data.** Chosen by the project lead.
- **Why:** the live Korean source gives titles only, so the live report cannot show requirement extraction on full text.
- **How:** `docs/04-requirements-test.md` gives the method, the numbers and the limits. `examples/uk-requirements-test/` holds a full run on 50 real UK notices (Open Government Licence) that was made without contact details. `tests/test_examples.py` fails if any committed example contains an email address or phone number.

**57. Kept: a tender whose only equipment is "other equipment" can be NO-GO (decision 50).** Chosen by the project lead.
- **Seen on the final live run** (`runs/20261202T163948435307Z`, GO 27, REVIEW 55, NO-GO 32): 13 of the 32 NO-GOs rested on Claude labelling every item "other equipment", which the prompt defines as clearly not electrical power equipment.
  - Most were right: a hoist crane, portable partial-discharge test kits, aviation lights.
  - Some were electrical items outside the product scope: neutral grounding resistors, a pole-mounted voltage regulator, line fuses.
  - Three could be in scope: a contactor (`CMA접촉기`), a current indicator (`전류지시계`) and a substation diagnosis system (`변전소 종합 예방진단 시스템`).
- **Choice:** keep the rule and state the limit, rather than send all 13 to REVIEW. It is a question for MING in the walkthrough.
- **The live report predates decision 55:** it was made by the image built before that fix. One English value in it adds a number: "annual unit price for 2026" from `'26년 연간단가`. Today's code would withhold that English and show only the quote.

## 3 December

**58. The $5 spending limit per run is removed.** Chosen by the project lead.
- **How:** `spend_limit_usd` is gone from `config/model.toml` and from the code. A run sends every request it needs. It still estimates its cost from token counts and records it in `agent.json` and the report. Claude requests still stop after a fatal error, such as an invalid key.
- **Evidence:** a test in `tests/test_llm.py` sends 30 requests and checks that none is held back.

**59. Without full documents, GO means "open the documents", not "bid".** Chosen by the project lead.
- **Why:** neither the brief nor MING defines GO. The brief asks the agent to decide "go or no-go"; MING defined only NO-GO: "only if bidding has closed or nothing in scope is being bought; everything else is flagged for the account manager" (round 1, item 3). ALIO's list file has four columns: title, institution, bid end date and date posted. Ratings, standards and who may bid are not among them, and on the 2 December run 0 of 82 GO and REVIEW tenders had full documents. Even full notice text rarely states ratings (decision 53). A plain "GO" could be read as "bid".
- **The cause is the brief's own condition:** public portals only (MING, round 2, item 2), and buyer portals are opened only once their terms are cleared (decision 11). MING expected this: they asked for "not in source" and for a count of full documents against titles only (round 2, item 3).
- **How:**
  - `docs/01-approach.md`: the GO line and the "Spec coverage" row say what GO means without documents. The success table now dates its figures 2 Dec, the run they quote.
  - The report's "Document coverage" section adds one sentence when any GO or REVIEW tender lacked full documents. It names the title, or the title and notice text, depending on what the source gave.
- **Evidence:** tests in `tests/test_report.py`, including one that the sentence is left out when every tender had full documents.
- **The live report predates this:** `submission/02-live-run-2026-12-02/report.md` was made before the change and does not have the sentence.

**60. A quote may differ from the source in the case of Latin letters; the card then shows the source's wording.** Chosen by the project lead.
- **Why:** a quote that differed only in case, such as `25.8kV` for the title's `25.8KV`, failed the check. The answer became "unclear" and the tender went to REVIEW: noise, mostly on English sources. But case can change a unit's meaning (`mW` and `MW`, `mVA` and `MVA`), so showing Claude's quote after such a match could show a misquote.
- **How:** `core/quotes.py` compares Latin letters without case. An exact match keeps Claude's quote, as before. A match only when case is ignored replaces Claude's quote with the source's own wording, so every quote shown is text from the source. Digits must still match exactly, and Korean, Chinese and Japanese text is not affected. Screening, assessment and requirement extraction all use this rule.
- **Evidence:** tests in `tests/test_general_questions.py`, `tests/test_screening.py` and `tests/test_requirements_and_dataset.py`, including `5 mW` shown as the source's `5 MW`.

**61. Three gaps in approval are closed.** Chosen by the project lead. Found while explaining the approval step.
- **A NO-GO could be overruled only through the JSON.** Approving a NO-GO is how a person overrules the agent, but the NO-GO table in `report.md` had no IDs. On the 2 December run, all 32 NO-GOs had an ID in `report.json` and none in the Markdown. The table now has an "ID for approval" column and says how to overrule.
- **An overruled NO-GO disappeared from `status`,** which skipped every NO-GO. It now lists a NO-GO once someone has decided on it; undecided NO-GOs stay out, so the list is still the GO and REVIEW work.
- **The hash covered only `report.json`,** although a person reads `report.md`, and the code comment said it was the Markdown. Each decision now saves both: `report_sha256` (JSON, as before) and `report_md_sha256`. `status` flags a change to either. An older entry without the Markdown hash is compared on the JSON only. Approval is refused if `report.md` is missing.
- **Evidence:** tests in `tests/test_approvals.py` and `tests/test_report.py`.
- **Still open:** approvals belong to one run folder and do not carry over to the next day's run (review B2).

**62. The delivered run is the live run of 3 December.** Chosen by the project lead.
- **Why:** the 2 December run was made before decisions 55 and 59–61. The 3 December run was made with the code that is delivered, so the report has the GO note, the NO-GO IDs and today's quote rules.
- **The run:** `runs/20261203T162547017192Z`, run locally with Python, not in Docker. Exit code 0: 10,882 records read, 2,898 open, 119 assessed (23 of them flagged by screening 538 new titles), GO 26, REVIEW 57, NO-GO 36. 130 Claude requests (11 Haiku, 119 Sonnet), $0.47, 19 minutes. 0 not screened, 0 not assessed, 0 answers that failed the quote check. One document lookup found 2 matching notices and was reported as failed rather than guessed.
- **Docker:** the last run in Docker is that of 2 December (decision 57), with the code before decisions 58–61.
- **The submission** holds this run as `02-live-run-2026-12-03`, with the Hong Kong feed's `Email`, `TelephoneNumber` and `Fax` fields emptied in all 45 records, as before. The figures in `docs/01-approach.md`, `README.md` and the walkthrough notes now come from this run.

**63. Sonnet stays at effort medium for assessment; requirement extraction runs at xhigh.** Chosen by the project lead.
- **Assessment:** the 165 labelled titles of the evaluation set (`runs/eval-20261201`) were assessed at medium and at high with today's prompt and rules (`runs/effort-test-20261203`). High changed 8 of 165 results, in both directions, within run-to-run variation: in an earlier repeat test, 13 of 179 assessments changed result between identical runs (README, Limits). Both missed the same 2 tenders (one notice listed twice, a "VFD transformer and DS"), made no "no" tender GO and had the same 2 answers fail the quote check. Cost $0.53 and $0.54. Sonnet wrote about 280 tokens per title at either effort: a title gives it little to think about. Screening was not changed.
- **Requirement extraction:** the 50 UK notices of the 2 December test were extracted at medium, high and xhigh (`runs/effort-test-spec-20261203`), all scored by one script against the 233 labelled key requirements:
  - right field: medium 177 (76%), high 186 (80%), xhigh 196 (84%);
  - on the card under any field: 88%, 89%, 94%;
  - cost for 50: $0.53, $0.62, $1.20; time 4.6, 5.3, 11.2 minutes;
  - items 439, 514, 558; near-duplicate pairs 33, 48, 52.

  The gain is in delivery places, standards and contract values. Medium scored 179 on 2 December by the same script, so its run-to-run variation is small. xhigh's is larger on long notices (see decision 64), so the size of the gain is uncertain: one 50-notice run per effort.
- **How:** `config/model.toml` has `effort = "xhigh"` under `[requirements]`. Extraction sends it with each request; assessment keeps the main effort. Without the setting, extraction uses the main effort as before. A value the API does not accept stops the run before any request.
- **Cost on live runs:** none today. ALIO gives titles only, so the live run sends no extraction requests. A full-text source would cost about $0.025 per GO or REVIEW tender instead of $0.01.
- **The UK example** was rerun with this setting on 3 December (15 notices extracted, 177 items, $0.57) and then again with decision 64's labels; the second run is the one delivered.
- **Evidence:** tests in `tests/test_requirements_split.py`. One run per effort, and the labels are a stand-in agent's, not yet checked by a person.

**64. Claude's English is labelled "MT"; the delivered reports are fresh runs that use it.** Chosen by the project lead.
- **Why:** "English by Claude, not evidence" stood beside every quote: 221 times in the live report. It made the cards hard to read.
- **How:** each translation now says "MT": `19면` (MT: 19 panels), and "English (MT)" for a title. The top of every report says once: "**MT** = machine translation by Claude. It is not evidence: the quoted source text is." English with a number not in its quote is shown as "MT not shown: it had numbers not in the quote". This replaces the labels of decision 28; the rule is unchanged. The JSON keys keep their full names.
- **Fresh runs, not edited reports:** both delivered reports were rerun with the API, so they come straight from the delivered code.
  - **Live,** `runs/20261203T175212579676Z`, run locally with Python: exit 0. Same source files as the run of decision 62 (identical SHA-256). 2,898 open, 121 assessed (96 keyword, 25 flagged by screening 538 titles), GO 25, REVIEW 58, NO-GO 38. 132 Claude requests (11 Haiku, 121 Sonnet), $0.48, 20 minutes. 0 not screened, 0 not assessed, 0 answers that failed the quote check, 0 failed lookups. It replaces the run of decision 62 as `02-live-run-2026-12-03`; the cleaned Hong Kong feed is unchanged, since the feed is byte-identical.
  - **UK example,** `runs/uk-example-mt-20261203`: 23 assessed, GO 1, REVIEW 13, NO-GO 9; 14 notices extracted at xhigh, 131 items, 2 with the English withheld, 0 quotes rejected; 48 requests, $0.51. Its README lists what differs from 2 December.
- **Seen in the reruns:** extraction at xhigh varies between runs on long notices. On one framework notice (RM4S) the first xhigh run found 12 of 12 labelled key requirements and the second 4 of 12. Both runs still beat medium on the notices all three extracted (51 and 42 of 54, against 39). Recorded in `docs/04-requirements-test.md`.
- **Evidence:** tests in `tests/test_report.py` and `tests/test_decision.py`.

**65. The report opens with a summary; the cards follow.** Chosen by the project lead.
- **Why:** the report was 121 cards one after another, 1,447 lines, with the KEPCO registration note and the list of facts not in source repeated on every card. A reader could not see the day's list without scrolling through all of it.
- **How:** `report.md` now reads, in order:
  1. **At a glance:** run time and sources, the counts, the cards closing within 3 days (marked ⚠), document coverage, and the GO note of decision 59;
  2. a **GO table** and **REVIEW tables** by group, one row per card, numbered G1… and R1…, with closing date, days left, English title (MT), buyer and why not GO;
  3. the **GO cards**, then the **REVIEW cards** by group, under the same numbers;
  4. the **NO-GO table**, now with the original title beside the English one;
  5. **Notes,** printed once: closing dates, "not in source", the fit classes, and numbered eligibility notes that each card refers to;
  6. **About this run.**

  On each card, the requirements found, what is not in source, the closing date with its source field, the documents and the links each have their own line. A lots table shows each lot's posting date, marked "new" if posted since the previous weekday, instead of a column that repeated "carried over"; Notes says once what new and carried over mean. `report.json` is unchanged.
- **Fresh runs, not edited reports:** both delivered reports were rerun with the API.
  - **Live,** `runs/20261203T213823444166Z`, run locally with Python after the posting-date change: exit 0. Same source files as the run of decision 64 (identical SHA-256). 2,898 open, 122 assessed (96 keyword, 26 flagged by screening 538 titles), GO 26, REVIEW 59, NO-GO 37. 133 Claude requests (11 Haiku, 122 Sonnet), $0.48, 19 minutes. 0 not screened, 0 not assessed, 0 answers that failed the quote check. Two document lookups failed at ALIO and are reported. It replaces the run of decision 64 as `02-live-run-2026-12-03`; the cleaned Hong Kong feed is unchanged, since the feed is byte-identical. The report is 1,122 lines. An earlier rerun the same evening with the layout but not the posting-date change (`runs/20261203T202300824862Z`, GO 25, REVIEW 58, NO-GO 36, $0.47) gave the same `report.md` when replayed offline through that code; it is not delivered.
  - **What differs from the run of decision 64,** all Claude's run-to-run variation: screening also flagged a grounding-rod works tender (NO-GO) and a train VCOR purchase (REVIEW), and not one LED lighting title; a UPS purchase for a nuclear plant went from NO-GO to GO, because Claude filed the UPS as power monitoring this time: a wrong category, which the quote check cannot catch (the limit of decision 57, the other way round), so this GO is a misreading; a portable partial-discharge kit went from NO-GO to REVIEW, because Claude named its equipment as GIS switchgear; an LED lighting title went from REVIEW to NO-GO. NO-GOs resting on "other equipment" alone: 6 of 37, against 8 of 38.
  - **UK example,** `runs/uk-example-layout-20261203`: 25 assessed, GO 1, REVIEW 13, NO-GO 11; 14 notices extracted at xhigh, 165 items, 4 with the English withheld, 0 quotes rejected; 50 requests, $0.53. On the 13 notices that every example run extracted, 51 of 54 labelled key requirements are under the right field (RM4S 12 of 12), against 42 in the run of decision 64 and 39 at medium on 2 December.
- **Docker:** the image was rebuilt with this code, including the posting-date change, and run live in an empty output folder (`runs/docker-test-posted-20261203`): exit 0. As a first run it screened all 2,806 open titles without a search term (110 flagged), assessed 206: GO 26, REVIEW 107, NO-GO 73. 263 Claude requests (57 Haiku, 206 Sonnet), $0.81, 37 minutes; 0 not screened, 0 not assessed; 3 document lookups failed. The API key is in none of its files. This image is the one in `submission/tender-radar-image.tar.gz`. An earlier build without the posting-date change passed the same test (`runs/docker-test-layout-20261203`, 200 assessed, $0.80).
- **Evidence:** tests in `tests/test_report.py`, `tests/test_pipeline.py` and `tests/test_assessment.py`.

## Open
- **"Up to 20" became all matches:** MING has not been told yet.
- **PCC consent request:** drafted, not sent. Sending it is the customer's decision.
- **Hong Kong e-Tendering System:** foreign suppliers may register, but the terms limit use to preparing tenders. The customer should register, not this project.
- **Korean specifications:** the official PPS bid-notice API on data.go.kr is free, lists no usage restrictions and returns attachment links (checked 2 December). Open: whether a foreign individual can get a key, whether it answers from outside Korea, and whether the g2b terms allow automatic download of the attachments. Apify was checked the same day and not used: its Korean actors wrap this API, and its Japanese actors read kkj.go.jp, whose robots.txt disallows all crawlers.
