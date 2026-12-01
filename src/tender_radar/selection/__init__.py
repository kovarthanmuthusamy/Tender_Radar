"""Step 2: decide which open tenders Claude assesses.

search_terms.py  the product search terms and ignore rules from config/product_profile.toml.
shortlist.py     dates (open or closed), merging repeats, and keyword matching.
screening.py     Claude Haiku reads titles without a search term and flags possible fits.
record.py        selection.json: every open notice and why it was or was not selected.
"""
