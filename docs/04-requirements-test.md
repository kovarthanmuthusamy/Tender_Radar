# Requirement extraction: how well it works

The brief asks for the key spec requirements of each tender. Our live Korean source, ALIO, lists titles only, so the live report shows only what a title states and marks the rest "not in source". To show the extraction step itself, we ran it on real tenders whose notices have full text, and measured it against labels written beforehand. This is a test, not live data.

## How it works
1. Claude Sonnet reads the notice text and fills fixed fields:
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
| | First set (1 Dec) | Second set (2 Dec) |
|---|---|---|
| Notices | 22 with full text: 5 Taiwan (Chinese), 17 UK | 50 UK, electrical CPV codes |
| Key requirements labelled | 99 | 233 |
| Found in the right field | 80 (81%) | 175 (75%) |
| On the card under any field | not measured | 88% |
| Not found at all | not measured | 12% |
| Quotes shown that are not in the text | 0 (code drops them) | 0 (code dropped 1: "called off" where the text has "called-off") |
| English withheld for an added number | 2.6% of items | 2.7% of items |
| Cost per notice | about $0.01 | about $0.01 |

- **Strong fields:** bid deadline, contract period and bid security. After decision 50, the first set had bid security 9 of 9 and rated voltage 5 of 5.
- **Weaker fields:** delivery place, quantity and who may bid, which are often long lists in framework notices, and other technical points, the most subjective field.
- **Ratings in UK notices:** UK notices rarely state them. Only 7 of 108 electrical notices on disk do; the specifications are in the tender documents. The rating fields are mostly empty because the text has none.
- **What was missed:** mostly items in long lists (the regions of each lot, value bands) and general wording the labeller counted as a requirement, such as "suitably qualified organisations".

## Is what it shows correct?
- **Quotes:** every quote on a card is in the source text. Code checks this, and in both sets no quote shown was missing from the text.
- **English:** the English is Claude's wording and is labelled "not evidence".
  - In the first set, a second Claude pass checked the English of 152 items and flagged 23. We read the 23 by hand: none stated anything false. 2 were in the wrong field, and the field definitions were then sharpened (decision 52). The other 129 items were not read by a person.
- **Things we tried and dropped:**
  - a second quote per item;
  - a keyword search of empty fields;
  - a Claude verifier pass, which flagged mostly correct items.

  The reasons are in decisions 51 and 52 and in the local test notes.

## Limits
- **Labels:** a separate Claude agent wrote them, blind, before any extraction. A person has not reviewed them yet. The labeller made mistakes too: it filed 4 performance guarantees as bid security, and they were corrected.
- **Sample size:** 72 notices is a small sample. Read 75% as "about three in four", not as a precise figure.
- **About 1 in 8 key requirements does not reach the card,** so every card links to the full notice.
- **Run-to-run variation:** the same notice can give a slightly different list on another run. Two real runs on the 13 long UK notices found 73 and 74 of 98 key requirements.

## See it
`examples/uk-requirements-test/report.md` is the full agent run on the 50 UK notices. The 14 GO and REVIEW tenders each have a "Key requirements from the notice text" block.

The detailed runs, labels and scripts are kept locally, because the full notice texts include contact details. They are summarised in `docs/decision-log.md`, decisions 50 to 53.
