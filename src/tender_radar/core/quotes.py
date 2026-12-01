"""The one rule for whether a quote from Claude appears in a source text.

Texts are compared after NFKC normalisation, which makes full-width and compatibility
characters equal to their plain forms (for example a non-breaking space to a space), after
every run of whitespace is reduced to one space, after spaces and line breaks next to Chinese,
Japanese or Korean letters are removed, and after every kind of dash becomes "-". Letters and
digits must match exactly, so a changed number can never pass.
"""

import re
import unicodedata

WHITESPACE = re.compile(r"\s+")
# Chinese, Japanese and Korean letters: a line break or space next to one is layout, not text.
CJK = r"[\u1100-\u11ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7a3]"
CJK_GAP = re.compile(rf"(?<={CJK})\s+|\s+(?={CJK})")
# Hyphens and dashes of every width count as one; digits are never changed.
DASHES = re.compile(r"[\u2010-\u2015\u2212\uff0d]")


def plain(text: str) -> str:
    text = DASHES.sub("-", unicodedata.normalize("NFKC", text))
    return CJK_GAP.sub("", WHITESPACE.sub(" ", text)).strip()


def quoted_in(quote: str, text: str) -> bool:
    """True if `quote` is a non-empty part of `text`, by the rule above."""
    wanted = plain(quote)
    return bool(wanted) and wanted in plain(text)
