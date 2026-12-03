# Example: the full agent on 50 real UK notices (a test, not live data)

The live Korean source gives tender titles only, so the live report cannot show requirement extraction from full text. This folder shows that step on real notices that do have text.

- **What ran:** the unchanged agent, `python -m tender_radar --dataset uk-equip.json`, with real Claude (Haiku screening, Sonnet assessment at effort medium and extraction at effort xhigh) on 3 December 2026.
- **Input:** 50 UK tender notices with an electrical CPV code, from Find a Tender (Cabinet Office). Downloaded on 1 and 2 December 2026 through its OCDS API. Contact points were left out when the test file was built.
- **The run day** is set to the dataset's date, 14 June 2026, so the notices count as open. Days left are counted from that date. The report heading says "TEST DATASET, not a live source".
- **Result:** 24 assessed, GO 1, REVIEW 14, NO-GO 9. Requirements were extracted from the notice text of all 15 GO and REVIEW tenders: 177 items, all with quotes found in the text by code. On 6 items the English is withheld because it had a number not in the quote. The run made 51 Claude requests and cost an estimated $0.57.
- **Against the 2 December run at effort medium:** 177 items instead of 125 (decision 63). Three things differ from that run, all Claude's normal run-to-run variation, since screening and assessment settings did not change: screening flagged an EV charging tender (NO-GO) instead of a festive lights one (NO-GO); a housing maintenance framework went from NO-GO to REVIEW; and one REVIEW moved from "supplied through a contractor" to "other doubts".
- **Files:**
  - `report.md`, the account manager's report;
  - `report.json`, the same content;
  - `agent.json`, the counts, time and cost.
- **How well it finds requirements:** see `docs/04-requirements-test.md`.
- **What is not committed:** the source files, the dataset and `claude.jsonl`. They contain the full notice texts; they are kept locally and available on request.

Contains public sector information licensed under the Open Government Licence v3.0 (<https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/>). Source: Find a Tender, <https://www.find-tender.service.gov.uk/>.
