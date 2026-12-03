"""The one rule for whether a quote from Claude appears in a source text.

Texts are compared after NFKC normalisation, which makes full-width and compatibility
characters equal to their plain forms (for example a non-breaking space to a space), after
every run of whitespace is reduced to one space, after spaces and line breaks next to Chinese,
Japanese or Korean letters are removed, and after every kind of dash becomes "-". Digits must
match exactly, so a changed number can never pass.

Upper and lower case of Latin letters count as one (decision 60), so "25.8kV" is found in
"25.8KV". Case can change a unit's meaning ("mW" and "MW"), so a quote found only this way is
replaced by the source's own wording: what is shown is always text from the source.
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


def _fold(char: str) -> str:
    """A Latin letter in lower case; every other character as it is. Never changes length."""
    lower = char.lower()
    if lower != char and len(lower) == 1 and unicodedata.name(char, "").startswith("LATIN"):
        return lower
    return char


def source_quote(quote: str, text: str) -> str | None:
    """The quote to show if `quote` is a non-empty part of `text` by the rule above, else None.

    An exact match keeps Claude's quote. A match only when case is ignored gives the source's
    own wording, normalised by `plain`.
    """
    wanted, source = plain(quote), plain(text)
    if not wanted:
        return None
    if wanted in source:
        return quote
    at = "".join(map(_fold, source)).find("".join(map(_fold, wanted)))
    return source[at : at + len(wanted)] if at >= 0 else None


def quoted_in(quote: str, text: str) -> bool:
    """True if `quote` is a non-empty part of `text`, by the rule above."""
    return source_quote(quote, text) is not None
