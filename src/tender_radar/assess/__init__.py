"""Step 3: ask Claude about each tender and keep only answers whose quotes check out.

llm.py           sends requests to Claude (or to files in test mode) and tracks cost.
assessment.py    the questions about one tender, and the checks on every answer.
requirements.py  extracts requirements from a tender's full text, when a source has it.
"""
