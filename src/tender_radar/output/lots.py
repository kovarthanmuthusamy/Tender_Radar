"""Lots of one buy, such as 16 load-break switch lots from one KEPCO purchase, share one card.

Grouping only changes how the report is laid out: every lot keeps its own ID, row and JSON
entry, and is approved on its own.
"""

import re
from collections.abc import Sequence

from tender_radar.decide.decision import ENGLISH, Decision

REFERENCE_CODE = re.compile(r"\[[A-Za-z0-9]{8,}\]")


# Korean, Chinese and Japanese letters. Model codes, numbers and quantity digits are dropped.
# Claude's English beside a quote is wording, not evidence, so lots are compared without it.
CLAUDES_ENGLISH = re.compile(r" \(" + re.escape(ENGLISH) + r": [^)]*\)")


WORDS = re.compile(r"[\uac00-\ud7a3\u3400-\u9fff\u3040-\u30ff]+")


def lot_key(decision: Decision) -> tuple[object, ...] | None:
    """Lots of one buy share a key: same source, buyer, closing date, result, fit and reasons
    (compared without Claude's English),
    and the same title words once the reference code, model codes and quantities are removed.
    A title with no Korean, Chinese or Japanese words is never grouped."""
    notice = decision.assessment.notice
    words = WORDS.findall(REFERENCE_CODE.sub("", notice.title[0].value))
    if len("".join(words)) < 2:
        return None
    return (
        notice.source_id,
        notice.buyer[0].value if notice.buyer else "",
        notice.closes.value if notice.closes else "",
        decision.result,
        decision.fit,
        tuple(CLAUDES_ENGLISH.sub("", reason) for reason in decision.reasons),
        tuple(words),
    )


def lots(decisions: Sequence[Decision]) -> list[list[Decision]]:
    """The decisions in their order, with lots of one buy put together at the first one."""
    groups: dict[object, list[Decision]] = {}
    for index, decision in enumerate(decisions):
        key = lot_key(decision)
        groups.setdefault(key if key is not None else ("single", index), []).append(decision)
    return list(groups.values())
