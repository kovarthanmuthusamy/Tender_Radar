# Requirement extraction: how well it works

The brief asks for the key spec requirements of each tender. Our live Korean source, ALIO, lists titles only, so the live report shows only what a title states and marks the rest "not in source". To show the extraction step itself, we ran it on real tenders whose notices have full text, and measured it against labels written beforehand. This is a test, not live data.

## How it works
1. Claude Sonnet, at effort xhigh (decision 63), reads the notice text and fills fixed fields:
   - ratings: voltage, current, breaking capacity, enclosure;
   - standards and certificates;
   - bid security, bid deadline, contract period and value;
   - delivery place and date, quantity;
   - who may bid;
   - other technical points.

   Anything else useful goes under "other information".
2. Each item has an exact quote from the text. Code checks that the quote is in the text; an item whose quote is not found is dropped and counted.
3. Code also checks Claude's English. If it has a number that is not in the quote, the English is withheld and only the quote is shown.
4. A text over 4,000 characters is read in parts of up to 3,000 characters, and repeated facts are merged (decision 53).
5. A field with nothing checked says "not in source". Nothing is inferred.

## Results
| | First set (1 Dec) | Second set (2 Dec) | Second set, effort xhigh (3 Dec) |
|---|---|---|---|
| Notices | 22 with full text: 5 Taiwan (Chinese), 17 UK | 50 UK, electrical CPV codes | the same 50 |
| Key requirements labelled | 99 | 233 | 233 |
| Found in the right field | 80 (81%) | 175 (75%) | 196 (84%) |
| On the card under any field | not measured | 88% | 94% |
| Not found at all | not measured | 12% | 6% |
| Quotes shown that are not in the text | 0 (code drops them) | 0 (code dropped 1: "called off" where the text has "called-off") | 0 (none dropped) |
| English withheld for an added number | 2.6% of items | 2.7% of items | 1.1% of items |
| Cost per notice | about $0.01 | about $0.01 | about $0.024 |

The first two sets ran at effort medium. The xhigh column is the setting the agent now uses.

### Effort (3 December)
The same 50 notices were run at three efforts with today's code, and all three scored by one script. It counts a label as found when an item's quote overlaps the label's quote, and is slightly more lenient than the 2 December count (it gives that run 179 instead of 175).

| Effort | Right field (of 233) | Any field | Items | Near-duplicate pairs | Cost for 50 | Time |
|---|---|---|---|---|---|---|
| medium | 177 (76%) | 88% | 439 | 33 | $0.53 | 4.6 min |
| high | 186 (80%) | 89% | 514 | 48 | $0.62 | 5.3 min |
| xhigh | 196 (84%) | 94% | 558 | 52 | $1.20 | 11.2 min |

- **Run-to-run variation.** At medium it was small: 177 today, 179 on 2 December. At xhigh it can be large on long notices. In two xhigh runs of the UK example, one long framework notice (RM4S) had 12 of its 12 labelled key requirements in the first and 4 of 12 in the second. On the 13 notices that both example runs and the medium run of 2 December extracted, the right-field counts were 51, 42 and 39 of 54. So xhigh did better than medium in every run, but by how much varies. One 50-notice run per effort is not enough to pin the gain down.
- **In the 50-notice run,** xhigh found 26 labelled requirements that medium missed, and missed 7 that medium found.
- **The gains are in the weak fields:** delivery place 38 to 45 of 46, standards 23 to 27 of 29, contract value 8 to 11 of 17. Examples: the value bands of uk-equip-10, the lot regions of uk-equip-20, the portal registration of uk-equip-23.
- **The cost:** cards are longer (27% more items) and have somewhat more near-duplicates, and extraction costs about 2.2 times as much.
- **Assessment stays at medium.** On the 165 labelled titles of the evaluation set, high changed 8 results against medium, within run-to-run variation, with the same 2 misses and no gain. Titles give Claude little to think about.

- **Strong fields:** bid deadline, contract period and bid security. After decision 50, the first set had bid security 9 of 9 and rated voltage 5 of 5.
- **Weaker fields:** delivery place, quantity and who may bid, which are often long lists in framework notices, and other technical points, the most subjective field.
- **Ratings in UK notices:** UK notices rarely state them. Only 7 of 108 electrical notices on disk do; the specifications are in the tender documents. The rating fields are mostly empty because the text has none.
- **What was missed:** mostly items in long lists (the regions of each lot, value bands) and general wording the labeller counted as a requirement, such as "suitably qualified organisations".

## Is what it shows correct?
- **Quotes:** every quote on a card is in the source text. Code checks this, and in both sets no quote shown was missing from the text.
- **English:** the English is Claude's wording and is labelled "MT" (machine translation), which the report says is not evidence.
  - In the first set, a second Claude pass checked the English of 152 items and flagged 23. We read the 23 by hand: none stated anything false. 2 were in the wrong field, and the field definitions were then sharpened (decision 52). The other 129 items were not read by a person.
- **Things we tried and dropped:**
  - a second quote per item;
  - a keyword search of empty fields;
  - a Claude verifier pass, which flagged mostly correct items.

  The reasons are in decisions 51 and 52 and in the local test notes.

## Limits
- **Labels:** a separate Claude agent wrote them, blind, before any extraction. A person has not reviewed them yet. The labeller made mistakes too: it filed 4 performance guarantees as bid security, and they were corrected.
- **Sample size:** 72 notices is a small sample, and each effort was run once. Read 84% as "about five in six", not as a precise figure.
- **About 1 in 16 key requirements does not reach the card,** so every card links to the full notice.
- **Run-to-run variation:** the same notice can give a slightly different list on another run. Two real runs on the 13 long UK notices found 73 and 74 of 98 key requirements.

## See it
`examples/uk-requirements-test/report.md` is the full agent run on the 50 UK notices. The 14 GO and REVIEW tenders each have a "Key requirements from the notice text" block.

The detailed runs, labels and scripts are kept locally, because the full notice texts include contact details. They are summarised in `docs/decision-log.md`, decisions 50 to 53.
