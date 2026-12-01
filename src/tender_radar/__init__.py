"""Tender radar: watch public tenders and prepare them for a person to review.

How a run works, and where each step lives:

1. collect/    Download each source's tender list, after checking that its rules allow it.
2. selection/  Keep open tenders with a product search term, plus those Claude Haiku flags.
3. assess/     Ask Claude Sonnet narrow questions about each tender; check every quote.
4. decide/     Code decides GO, REVIEW or NO-GO and the fit class from the checked answers.
5. output/     Write the report; record a person's approval.

core/ holds what every step shares: the notice record, the errors and the quote rule.
pipeline.py runs steps 2 to 5 in order; __main__.py is the command line and runs step 1.

The rule behind the design: the model reads, code decides. Nothing reaches a buyer without
a person's approval, and the program has no code that contacts anyone.
"""
