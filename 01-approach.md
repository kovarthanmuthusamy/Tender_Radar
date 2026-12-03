# Tender radar: approach

**The idea:** the model reads, code decides. Claude answers focused questions about each tender and quotes the source for every answer. Code checks each quote, then decides, classifies the fit and writes the brief. A person approves before any contact.

## Design choices
| Common approach | What real tenders showed | My design |
|---|---|---|
| An LLM reads each tender and decides | Verdicts vary between runs (13 of 179 changed between two identical runs), and missing ratings get filled in | Claude describes with quotes; code decides from the checked quotes. A missing value is shown as "not in source" |
| Keyword search | Different wording slips through (분전함, 配電設備; on Taiwan data, keywords found 1 of 3 clear fits), and some hits are noise ("GIS" in "DGIST", GIS mapping software) | Keywords **plus** a fast Haiku screen of the new titles. The assessment sorts out the noise, with no word lists |
| Model screening alone | Haiku passed over 3 relevant tenders that keywords caught | Both together. Screening only ever adds tenders |
| "Top 20" by rank | A cap hides tenders | Every match is assessed; the ordering keeps the reading load light |
| Scraping portals for full specs | Specs sit behind supplier logins or terms that forbid it (KEPCO, Taiwan PCC's "retrieval system" clause) | The agent respects the terms, reports requirements from the public text, and opens a buyer portal as soon as it is cleared |

## Model or code
- **Code:**
  - downloading, after checking robots.txt and AI opt-outs; saving each file with its SHA-256
  - dates, open or closed, deduplication and keyword selection
  - checking every quote and number
  - the GO, REVIEW or NO-GO decision and the fit score: a class from checked facts (3 strong, 2 possible, 1 weak, 0 none)
  - document lookups, the report, and the approval record
- **Model:**
  - **Screening:** Claude Haiku, about 1 cent a day.
  - **Assessment:** Claude Sonnet. It names the equipment, says whether the tender is a part or a whole product and how it is bought, says what any voltage describes, and lists the requirements stated.
  - **Requirement extraction from full text,** wherever a source offers it. On 50 real UK notices, 94% of the key requirements reached the card and 84% under the right field, with Sonnet at effort xhigh for this step (`docs/04-requirements-test.md`).
- **Rule:** every model output in the report carries a quote that code has found in the source.
- **General questions, not dataset patches.** A result is improved by sharpening a general question and checking it against the whole evaluation set, so each fix carries over to new sources and languages. Only law the model cannot know, such as Korea's SME-only product list, is kept as data.

## What the agent decides alone
- **NO-GO,** always with a checked reason that nothing in scope is bought: a service only, excluded equipment, or equipment above 52 kV. All NO-GOs sit in one short table with their IDs, so a person can review and overrule any of them in a minute.
  - "Excluded equipment" rests on Claude's category for each item, which is why the table stays short and easy to check. In the latest run, 6 of 37 NO-GOs rested on "other equipment" alone: portable partial-discharge test kits, LED light fittings, a lift and grounding rods.
- **Order, fit class, and what to look up.**
- **What stays with people:**
  - GO is a recommendation. From a title, it means "a strong fit: open the documents". Ratings, standards and who may bid are shown wherever the source states them, and marked "not in source" otherwise.
  - A person approves or rejects each tender with the `approve` command. Each decision is saved with the SHA-256 of both report files, and a NO-GO can be overruled the same way.
  - The program contains no code that contacts anyone.

## Reconciling the two voices
"Missing one costs more than reading ten" governs **selection**: wide, union-based, and nothing dropped silently. Doubt means REVIEW, never NO-GO.

"Send me noise and I stop opening it" governs **presentation**:
- The report opens with a summary: the counts, the tenders closing within 3 days, and a table with one row per GO and REVIEW tender (closing date, days left, buyer and why not GO). The cards follow in the same order.
- GO comes first.
- REVIEW is grouped: supplied through a contractor, spare parts and kits, other doubts, and last, "No in-scope equipment named".
- Lots of one buy share one card, with a row and an ID per lot.
- Each card says whether the tender is new or carried over, and how many days are left.
- NO-GO is a single table.
- Every card gives the reason in one line, with the source link.

The account manager reads the top; the regional lead can audit everything.

## Measuring success
| Measure | How | Latest live run |
|---|---|---|
| Missed tenders | Weekly sample of unselected open titles, read by a person | In a sample check, Haiku screening caught 6 of the 8 clear fits that keyword selection alone missed. The weekly sample tracks this from the first week |
| Noise | Share of GO and REVIEW the account manager rejects (`approvals.jsonl`) | Tracked from the first approvals |
| Speed | Days from publication to the report | Daily run; new titles screened the same day |
| Invented facts | Code checks every quote and number against the source; a person spot-checks the reading | Every fact shown carries its quote, matched to the source by code. The quote is always on the card, so a reader can confirm Claude's reading at a glance |
| Runs unattended | Exit code: 0 complete, 2 incomplete with the reason stated | Exit 0 on both runs. Daily run: 2,898 open tenders → 122 assessed → 26 GO, 59 REVIEW, 37 NO-GO; $0.48; 19 minutes. First run of the submitted Docker image, which screens every open title once: 206 assessed → 26 GO, 107 REVIEW, 73 NO-GO; $0.81; 37 minutes |
| Spec coverage | Tenders with full documents vs titles only | 85 GO and REVIEW tenders, all assessed from their titles. ALIO lists every attachment with its address (325 of 331 on buyers' portals), ready to open once a portal is cleared, and full-text extraction is built and tested (`docs/04-requirements-test.md`). A GO is the signal to open the documents. This keeps to public sources and buyer portals' terms, as the brief requires |

## Stack
Python 3.12 in Docker, the official Anthropic SDK with structured outputs, and 422 automated tests. It is plain code rather than an agent framework, because the steps are fixed and each must be reproducible. Sources: ALIO, which lists the bids of Korean public institutions such as KEPCO and Korail, and Hong Kong's GLD feed.

**Ready to grow:** the customer's own supplier accounts plug into the same collection step, for example Hong Kong's e-Tendering System, which foreign suppliers may join, or Taiwan's PCC with its consent. These open the full specifications, and the assessment stays the same.
