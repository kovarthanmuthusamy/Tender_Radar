"""Step 1: download the sources, after checking robots.txt, AI opt-outs and terms.

transport.py   sends one HTTP request; retrying() wraps it with waits.
access.py      reads robots.txt, tdmrep.json and opt-out headers.
fetch.py       downloads a file only if the access checks pass.
runs.py        reads every source for a run and saves what was downloaded.
sources/       one reader per source (Korea's ALIO list, Hong Kong's GLD feed, test datasets).
documents.py   looks up each selected tender's notice and attachments on ALIO; opens none.
"""
