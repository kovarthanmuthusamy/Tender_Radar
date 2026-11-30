"""The one rule for whether a quote from Claude appears in a source text.

Texts are compared after NFKC normalisation, which makes full-width and compatibility
characters equal to their plain forms (for example a non-breaking space to a space), and
after every run of whitespace is reduced to one space. Nothing else is allowed to differ.
"""

import re
import unicodedata

WHITESPACE = re.compile(r"\s+")


def plain(text: str) -> str:
    return WHITESPACE.sub(" ", unicodedata.normalize("NFKC", text)).strip()


def quoted_in(quote: str, text: str) -> bool:
    """True if `quote` is a non-empty part of `text`, by the rule above."""
    wanted = plain(quote)
    return bool(wanted) and wanted in plain(text)
