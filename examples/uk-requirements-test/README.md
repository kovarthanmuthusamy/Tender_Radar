# Example: the full agent on 50 real UK notices (a test, not live data)

The live Korean source gives tender titles only, so the live report cannot show requirement extraction from full text. This folder shows that step on real notices that do have text.

- **What ran:** the unchanged agent, `python -m tender_radar --dataset uk-equip.json`, with real Claude (Haiku screening, Sonnet assessment at effort medium and extraction at effort xhigh) on 3 December 2026.
- **Input:** 50 UK tender notices with an electrical CPV code, from Find a Tender (Cabinet Office). Downloaded on 1 and 2 December 2026 through its OCDS API. Contact points were left out when the test file was built.
- **The run day** is set to the dataset's date, 14 June 2026, so the notices count as open. Days left are counted from that date. The report heading says "TEST DATASET, not a live source".
- **Result:** 25 assessed, GO 1, REVIEW 13, NO-GO 11. Requirements were extracted from the notice text of all 14 GO and REVIEW tenders: 165 items, all with quotes found in the text by code. On 4 items the English is withheld because it had a number not in the quote. The run made 50 Claude requests and cost an estimated $0.53.
- **Against the 2 December run at effort medium** (decision 63): on the 13 notices both runs extracted, 51 of their 54 labelled key requirements are under the right field, against 39. Most of the gap is one long framework notice (RM4S): 12 of 12, against 3. Two earlier runs with the same settings on 3 December found 51 and 42 of the 54, the second only 4 of 12 on RM4S: on long notices, results vary between runs.
- **Results that differ from 2 December,** all Claude's run-to-run variation in screening and assessment, whose settings did not change:
  - screening also flagged a second EV charging tender (NO-GO);
  - an office fit-out went from REVIEW to NO-GO: Claude named sockets, data cabling, acoustic treatment, a kitchenette and fire extinguishers, all outside the product scope;
  - a housing maintenance framework went from NO-GO to REVIEW.
- **Files:**
  - `report.md`, the account manager's report;
  - `report.json`, the same content;
  - `agent.json`, the counts, time and cost.
- **How well it finds requirements:** see `docs/04-requirements-test.md`.
- **What is not committed:** the source files, the dataset and `claude.jsonl`. They contain the full notice texts; they are kept locally and available on request.

Contains public sector information licensed under the Open Government Licence v3.0 (<https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/>). Source: Find a Tender, <https://www.find-tender.service.gov.uk/>.
