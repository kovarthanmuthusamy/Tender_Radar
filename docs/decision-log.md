# Decision log

The project lead approved every decision below before it was built. Facts about the sources are in `docs/sources.md`. MING Labs' answers are in `docs/answers for question.txt` and `docs/answers-round-2.txt`.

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
- Spending limit: requests stop at $5 per run.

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

**17. Keyword false hits removed.**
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
- Such tenders, and titles with an SME marker, get a REVIEW reason that quotes the word found.
- The report also notes KEPCO's reported supplier registration.
- **Why:** a global manufacturer probably cannot bid on these. On the live data, 6 of 22 GOs moved to REVIEW, and the load-break switch GOs stayed GO.
- **Evidence:** `config/bidder_rules.toml` (with the official links), `replay-20261130`.

**24. A test mode without an API key (`--claude-files`).** Requests and answers are saved as files, and reports name the model as "answered from files".
- **Why:** it lets the whole pipeline be tested, including inside Docker, at no cost. Saved real answers can also be replayed with new rules.
- **Evidence:** `agent-files-test-20261130` (exit code 0), `replay-20261130`.

## 1 December: fit as a class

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

**26. "(일반)" is not a bidder limit.** The requirement kind is now `bidder_limit`: Claude lists only limits on who may bid. In Korean titles, (일반) means open to all bidders, and (지역) means a regional limit.
- **Why:** in the Docker live run, 6 lots marked (일반) went to REVIEW as "restricted".
- **Evidence:** `bidder-limit-check-20261201`, two runs on 35 real titles: (일반) 17 of 17 GO with no limit reason; (지역) 16 of 16 REVIEW with the regional reason.

**27. A product search term blocks a NO-GO that rests only on "excluded equipment".** The tender goes to REVIEW (fit 2, "Other doubts"), and the reason names the term. A service-only or above-52 kV NO-GO is not affected.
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

## Open
- **"Up to 20" became all matches:** MING has not been told yet.
- **TED data:** European notices downloaded by the screening research for offline tests. The use needs confirming or rejecting; the data is kept only in a temporary folder.
- **PCC consent request:** drafted, not sent. Sending it is the customer's decision.
- **Hong Kong e-Tendering System:** foreign suppliers may register, but the terms limit use to preparing tenders. The customer should register, not this project.
- **Korean data.go.kr key:** appears to be unavailable to foreign individuals.
- **The Docker image has not been built yet.** It is planned for 1 December, first with `--claude-files` and then with the key.
