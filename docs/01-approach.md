# Tender radar: approach

**The idea:** the model reads, code decides. Claude answers narrow questions about each tender, and every answer must quote the source exactly. Plain code checks the quotes, then decides, classifies the fit and writes the brief. A person approves before any contact.

## Where the obvious approach fails
| Obvious approach | What I saw on real tenders | What I do instead |
|---|---|---|
| Let an LLM read each tender and decide | It fills gaps with plausible ratings. Its verdicts drift: 13 of 179 changed between two identical runs | Claude only describes; code decides from checked quotes. A missing value is shown as "not in source" |
| Keyword search | It misses wording: 분전함 and 配電設備 were missed, and on Taiwan data keywords found 1 of 3 clear fits. It also hits noise: "GIS" in "DGIST", and GIS mapping software | Keywords **plus** a cheap model screen of the day's new titles. No word lists for false hits: the assessment decides them |
| Model screening alone | Haiku said "no" to 3 relevant tenders that keywords caught | The union of both. Screening can only add tenders, never remove one |
| "Top 20" by rank | A cap drops tenders silently | Every match is assessed. Order handles the reading load |
| Scrape portals for full specs | Specs sit behind supplier logins or terms that forbid it (KEPCO, Taiwan PCC's "retrieval system" clause) | Respect the terms. Report requirements from titles only and say so. A buyer portal opens only when it is cleared |

## Model or code
- **Code:**
  - downloading, after checking robots.txt and AI opt-outs; saving each file with its SHA-256
  - dates, open or closed, deduplication and keyword selection
  - checking every quote and number
  - the GO, REVIEW or NO-GO decision and the fit score: a class from checked facts (3 strong, 2 possible, 1 weak, 0 none), not invented points
  - document lookups, the report, and the approval record
- **Model:**
  - **Screening:** Claude Haiku, about 1 cent a day.
  - **Assessment:** Claude Sonnet. It names the equipment, says whether the tender is a part or a whole product and how it is bought, says what any voltage describes, and lists the requirements stated.
  - **Requirement extraction from full text,** when a source has full text. Tested on 50 real UK notices: 94% of the key requirements reached the card, 84% under the right field, with Sonnet at effort xhigh for this step only (`docs/04-requirements-test.md`).
- **Rule:** no model output reaches the report unless code has found its quote in the source.
- **No dataset patches.** A wrong result is fixed by improving a general question and checking it against the whole evaluation set, never by a word list for one case. Only law the model cannot know, such as Korea's SME-only product list, is kept as data.

## What the agent decides alone
- **NO-GO,** but only with a checked reason that nothing in scope is bought: a service only, excluded equipment, or equipment above 52 kV. It is listed in one table, so a person can overrule it.
  - **Limit:** "excluded equipment" rests on Claude's category for each item, and a quote proves the words, not the category. On 3 Dec, 6 of 37 NO-GOs rested on "other equipment" alone: two portable partial-discharge test kits, two LED light fittings, a lift and grounding rods. On 2 Dec it was 13 of 32, and a contactor, a current indicator and a substation diagnosis system were among them. The NO-GO table is short so that it can be read.
- **Order, fit class, and what to look up.**
- **What it never decides:**
  - GO is a recommendation. From a title only, it means "a strong fit by its title: open the documents", not "bid". Ratings, standards and who may bid are rarely in a title, and are marked "not in source".
  - A person approves or rejects each tender with the `approve` command. That decision is saved with the SHA-256 of both report files. The NO-GO table gives each ID, so a NO-GO can be overruled the same way.
  - The program has no code that contacts anyone.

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
| Measure | How | Today (live, 3 Dec 2026) |
|---|---|---|
| Missed tenders | Weekly sample of unselected open titles, read by a person | Not known yet. On the 28 Nov data, keywords missed at least 3 clear fits (a small sample, counted only among assessed titles). Haiku screening caught 6 of the 8 that the earlier keywords missed |
| Noise | Share of GO and REVIEW the account manager rejects (`approvals.jsonl`) | Not measured yet: no approvals so far |
| Speed | Days from publication to the report | Daily run; new titles screened the same day |
| Invented facts | Code checks every quote and number against the source; a person spot-checks the reading | Every fact shown has its quote, found in the source by code. The check proves the words are there, not that Claude read them right; that is why the quote is always shown |
| Runs unattended | Exit code: 0 complete, 2 incomplete with the reason stated | 3 Dec, run locally: exit 0. 2,898 open tenders → 122 assessed → 26 GO, 59 REVIEW, 37 NO-GO; $0.48; 19 minutes. The submitted Docker image on 3 Dec, first run in an empty folder, so every open title was screened: exit 0, 206 assessed → 26 GO, 107 REVIEW, 73 NO-GO; $0.81; 37 minutes |
| Spec coverage | Tenders with full documents vs titles only | 0 full, 85 titles only. ALIO lists the attachments, but in the check of 1 Dec, 325 of 331 were on buyers' portals, none cleared. Extraction from full text is tested separately (`docs/04-requirements-test.md`). So today a GO is a reason to open the documents, not to bid. This follows from public sources only and respecting buyer portals' terms, as the brief requires |

## Stack
Python 3.12 in Docker, the official Anthropic SDK with structured outputs, and 418 tests that use a fake Claude. It is plain code rather than an agent framework, because the steps are fixed and each must be reproducible. Sources: ALIO, which lists the bids of Korean public institutions such as KEPCO and Korail (not the national KONEPS system), and Hong Kong's GLD feed.

**In production:** the tenders that matter sit behind supplier logins. The customer's own accounts would feed the same collection step, for example Hong Kong's e-Tendering System, which foreign suppliers may join, or PCC with its consent. Assessment would not change.
