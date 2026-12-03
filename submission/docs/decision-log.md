# Decision log: the key decisions

The ten decisions that shape how the agent works. The project lead approved each one before it was built. The full log, with every smaller decision, its test evidence and the local test folders, is available on request. Facts about each source are in `docs/sources.md`.

**1. A source is used only if its terms allow automated use and it does not block AI crawlers.**
- An official open-data feed under an open licence counts as allowing automated use. Anything unclear is excluded and listed for review.
- **Why:** the brief says to respect paywalls, logins and AI opt-outs, and one bad source would break the "public sources only" condition.

**2. Code collects, selects, checks and decides; Claude reads and quotes; a person approves.**
- Nothing reaches a buyer: a person approves or rejects each tender, and that decision is recorded with the SHA-256 of the report.
- **Why:** "invent nothing". A model that decides can fill gaps; a model that must quote can be checked.

**3. Claude answers questions; code decides.**
- Claude answers fixed questions about each tender: what equipment is named, whether any equipment is bought, whether it is a part, how it is bought, what any voltage describes, who may bid. Every answer must quote the source. Code turns the checked answers into GO, REVIEW or NO-GO with the rules in `config/assessment.toml`.
- **Why:** this was chosen over Claude giving the score itself. Rules in code give the same result for the same answers, and each result can be traced to its rule.

**4. Doubt is never NO-GO.**
- NO-GO needs a checked reason that nothing in scope is bought: Claude quoted that no equipment is bought, all named equipment is outside the scope, or the equipment is above 52 kV. Tenders whose bidding has closed are left out before assessment.
- A tender with too little information is REVIEW, with its reason. If the title has a core product search term, Claude's reading alone cannot make it NO-GO, unless Claude quoted that no equipment is bought.
- **Why:** MING's definition: NO-GO only if bidding has closed or nothing in scope is being bought; everything else is flagged for the account manager. Missing one tender costs more than reading ten.

**5. Every quote is checked against the source by code.**
- A quote may differ from the source only in spacing, character width, line breaks next to Chinese, Japanese or Korean letters, dash variants and the case of Latin letters. Letters and digits must otherwise match exactly. After a match that ignored case, the card shows the source's own wording, because case can change a unit (`mW` and `MW`).
- If Claude's English for a quantity or a model code has a number that is not in its quote, the answer is not used and is listed as not verified. For any other requirement, the quote is shown and the English is withheld.
- Claude's English is labelled "MT", machine translation, which the report says is not evidence.
- **Why:** a quote that is in the source can be trusted; English and numbers that Claude adds cannot.

**6. General questions, not patches for one dataset.**
- Wrong results are fixed by improving a general question and checking it against the whole evaluation set, never by a word list for one case. For example, "Does this contract buy any equipment?" replaced a list of Korean service words. Only law the model cannot know, such as Korea's SME-only product list, is kept as data.
- **Why:** a patch fits one dataset and does not help with a new source or language. On 165 labelled tenders from Korea and Taiwan, the general version caught the same 26 of 26 fits and 26 of 28 possible fits as the patched one, with no wrong NO-GO. The labels were written by a separate Claude agent, not yet checked by a person.

**7. Keywords plus Claude Haiku screening select what Claude Sonnet assesses.**
- Every open tender with a product search term is assessed. Haiku also reads the open titles without one, posted since the last complete run, and flags possible fits. Screening can only add tenders, never remove one. A missed day is caught up on the next run.
- **Why:** keywords miss tenders worded differently. On the same 3,157 titles, Haiku found the same 4 of 8 clear fits that keywords missed as Sonnet did, for $0.10 instead of $0.99. Keywords stay as a free safety net, because Haiku said "no" to 3 relevant tenders that keywords caught.

**8. The fit score is a class decided by code, not points.**
- 3 strong: in-scope equipment, bought directly, no doubt (every GO). 2 possible: possibly in scope, through a contractor, a part or kit, or a stated restriction. 1 weak: no in-scope equipment named. 0: NO-GO.
- **Why:** the brief asks for "a fit score" without defining it, and MING's answers ask only for classification. Weighted points would be made-up numbers that no salesperson has checked; a class from checked facts is not.

**9. Buyer documents are opened only from buyer portals cleared for automated use. None is cleared yet.**
- ALIO lists each tender's attachments, but almost all sit on buyers' portals (325 of 331 when checked on 1 December). The report lists each file's name and address and opens none. A requirement the source does not show is reported as "not in source", and the report counts tenders with full documents and with titles only.
- **Why:** respect logins and terms of use; the rights in these documents are the buyers'.

**10. Without full documents, GO means "open the documents", not "bid".**
- The Korean source gives four columns: title, institution, closing date and date posted. Ratings, standards and who may bid are rarely in a title. The report says this whenever a GO or REVIEW tender lacks full documents.
- **Why:** neither the brief nor MING defines GO, and a plain "GO" could be read as "bid".
