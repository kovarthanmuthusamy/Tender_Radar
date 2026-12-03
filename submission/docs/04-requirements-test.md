# Requirement extraction: how well it works

The brief asks for the key spec requirements of each tender. Our live Korean source, ALIO, publishes titles, so the live report shows what each title states and marks the rest "not in source". To show the extraction step at full strength, we ran it on real tenders whose notices have full text and measured it against labels written beforehand. This is a test set, separate from the live data.

## How it works
1. Claude Sonnet, at effort xhigh, reads the notice text and fills fixed fields:
   - ratings: voltage, current, breaking capacity, enclosure;
   - standards and certificates;
   - bid security, bid deadline, contract period and value;
   - delivery place and date, quantity;
   - who may bid;
   - other technical points.

   Anything else useful goes under "other information".
2. Each item carries an exact quote from the text. Code confirms that the quote is in the text, so every item shown is anchored in the source.
3. Code also checks Claude's English. If it contains a number that is not in the quote, the card shows the quote alone.
4. A text over 4,000 characters is read in parts of up to 3,000 characters, and repeated facts are merged.
5. A field with nothing confirmed says "not in source". Nothing is inferred.

## Results
| | First set | Second set | Second set, effort xhigh |
|---|---|---|---|
| Notices | 22 with full text: 5 Taiwan (Chinese), 17 UK | 50 UK, electrical CPV codes | the same 50 |
| Key requirements labelled | 99 | 233 | 233 |
| Found in the right field | 80 (81%) | 175 (75%) | **196 (84%)** |
| On the card under any field | not measured | 88% | **94%** |
| Quotes shown that are not in the text | 0 | 0 | 0 |
| English withheld for an added number | 2.6% of items | 2.7% of items | 1.1% of items |
| Cost per notice | about $0.01 | about $0.01 | about $0.024 |

The first two sets ran at effort medium. The agent now uses xhigh, the setting in the last column.

### Choosing the effort
The same 50 notices were run at three efforts with the current code and scored by one script. The script counts a label as found when an item's quote overlaps the label's quote.

| Effort | Right field (of 233) | Any field | Items | Near-duplicate pairs | Cost for 50 | Time |
|---|---|---|---|---|---|---|
| medium | 177 (76%) | 88% | 439 | 33 | $0.53 | 4.6 min |
| high | 186 (80%) | 89% | 514 | 48 | $0.62 | 5.3 min |
| xhigh | 196 (84%) | 94% | 558 | 52 | $1.20 | 11.2 min |

- **xhigh found 26 labelled requirements that medium missed** (and 7 the other way round).
- **The gains are in the fields that matter for a bid decision:** delivery place 38 to 45 of 46, standards 23 to 27 of 29, contract value 8 to 11 of 17. Examples: the value bands of uk-equip-10, the lot regions of uk-equip-20, the portal registration of uk-equip-23.
- **xhigh came out ahead of medium in every run.** Medium is very stable between runs (177 and 179 of 233). At xhigh, long notices vary more: on the 13 notices extracted in all three UK example runs and the medium run, the right-field counts were 51, 42 and 51 of 54, against 39 at medium.
- **The trade-off:** cards are richer (27% more items, with somewhat more near-duplicates), and extraction costs about 2.2 times as much, still about 2.4 cents a notice.
- **Assessment stays at medium.** On the 165 labelled titles of the evaluation set, high gave the same accuracy as medium. A title is short, so the extra thinking pays off on full notice texts.

### By field
- **Strongest fields:** bid deadline, contract period and bid security. The first set had bid security 9 of 9 and rated voltage 5 of 5.
- **Fields with the most room to grow:** delivery place, quantity and who may bid, which are often long lists in framework notices, and other technical points, the most open-ended field.
- **Ratings in UK notices:** UK notices usually leave ratings to the tender documents (7 of 108 electrical notices on disk state them), so the rating fields stay empty when the text has none.
- **What was missed:** mostly items in long lists (the regions of each lot, value bands) and general wording the labeller counted as a requirement, such as "suitably qualified organisations".

## Is what it shows correct?
- **Quotes:** every quote on a card is in the source text. Code confirms this for every item, in every set.
- **English:** the English is Claude's wording, labelled "MT" (machine translation); the quote is the evidence.
  - In the first set, a second Claude pass reviewed the English of 152 items and flagged 23. We read the 23 by hand: none stated anything false, and 2 were in the wrong field, which led to sharper field definitions.
- **Simpler by design:** a second quote per item, a keyword search of empty fields and a Claude verifier pass were all tried. None improved the result, so the step stays lean. The details are in the full decision log, available on request.

## Reading the numbers
- **Labels:** a separate Claude agent wrote them, blind, before any extraction, and 4 of its own mislabels were corrected. A review by a person is the natural next step.
- **Sample size:** 72 notices in all. Read 84% as "about five in six".
- **Every card links to the full notice,** so the roughly 1 in 16 key requirements not on the card is one click away.
- **Consistency:** two runs on the 13 long UK notices found 73 and 74 of 98 key requirements.

## See it
`examples/uk-requirements-test/report.md` is the full agent run on the 50 UK notices. The 14 GO and REVIEW tenders each have a "Key requirements from the notice text" block.

The detailed runs, labels and scripts are kept locally, because the full notice texts include contact details, and are available on request.
