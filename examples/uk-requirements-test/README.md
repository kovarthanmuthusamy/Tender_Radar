# Example: the full agent on 50 real UK notices (a test, not live data)

The live Korean source gives tender titles only, so the live report cannot show requirement extraction from full text. This folder shows that step on real notices that do have text.

- **What ran:** the unchanged agent, `python -m tender_radar --dataset uk-equip.json`, with real Claude (Haiku screening, Sonnet assessment and extraction) on 2 December 2026.
- **Input:** 50 UK tender notices with an electrical CPV code, from Find a Tender (Cabinet Office). Downloaded on 1 and 2 December 2026 through its OCDS API. Contact points were left out when the test file was built.
- **The run day** is set to the dataset's date, 14 June 2026, so the notices count as open. Days left are counted from that date. The report heading says "TEST DATASET, not a live source".
- **Result:** 24 assessed, GO 1, REVIEW 13, NO-GO 10. Requirements were extracted from the notice text of all 14 GO and REVIEW tenders: 125 items, all with quotes found in the text by code. On 4 items the English is withheld because it had a number not in the quote. The run made 50 Claude requests and cost an estimated $0.33.
- **Files:**
  - `report.md`, the account manager's report;
  - `report.json`, the same content;
  - `agent.json`, the counts, time and cost.
- **How well it finds requirements:** see `docs/04-requirements-test.md`.
- **What is not committed:** the source files, the dataset and `claude.jsonl`. They contain the full notice texts; they are kept locally and available on request.

Contains public sector information licensed under the Open Government Licence v3.0 (<https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/>). Source: Find a Tender, <https://www.find-tender.service.gov.uk/>.
