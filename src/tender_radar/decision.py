"""GO, REVIEW or NO-GO, decided by fixed rules from checked facts. Claude decides nothing here.

MING Labs' rule (docs/answers for question.txt, item 3): the agent says no-go on its own only
if bidding has closed or nothing in scope is being bought; everything else goes to the
account manager. Closed notices never reach this step (shortlist.py leaves them out), so
NO-GO here always means a checked exclusion.
"""

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from enum import StrEnum

from tender_radar.assessment import Assessment, Flag, Outcome
from tender_radar.notice import Notice

DIRECT = ("direct_supply_stated", "direct_supply_inferred")
PURCHASE_WORDS = {
    "direct_supply_stated": "purchase stated",
    "direct_supply_inferred": "purchase inferred from the item and count; no purchase word",
    "works_with_supply_stated": "works contract that states supply",
    "works_supply_not_shown": "works contract; supply not shown",
    "service_only": "service only",
    "unclear": "type of purchase unclear",
}


class Result(StrEnum):
    GO = "GO"
    REVIEW = "REVIEW"
    NO_GO = "NO-GO"


ORDER = (Result.GO, Result.REVIEW, Result.NO_GO)


@dataclass(frozen=True)
class Decision:
    assessment: Assessment
    result: Result
    score: int
    reasons: tuple[str, ...]
    """Why the result is REVIEW or NO-GO. Empty for GO."""
    reasoning: str
    """Written by code from checked facts only."""
    closes_sort_key: str = "9999-12-31"

    def __post_init__(self) -> None:
        # Every REVIEW and NO-GO must say why; a GO must have no doubt left.
        if (self.result is Result.GO) == bool(self.reasons):
            raise ValueError(f"{self.result} with reasons {self.reasons!r}")


def _quoted(answer: str, quote: str) -> str:
    return f"{answer} (`{quote}`)" if quote else answer


def reasoning(assessment: Assessment) -> str:
    if assessment.outcome is Outcome.NOT_ASSESSED:
        return f"Not assessed: {assessment.detail}. Read the notice in full."
    parts = []
    named = [_quoted(item.answer.replace("_", " "), item.quote) for item in assessment.equipment]
    parts.append("Equipment: " + ("; ".join(named) if named else "none named"))
    if assessment.item_kind is not None:
        parts.append(
            "Item: "
            + _quoted(assessment.item_kind.answer.replace("_", " "), assessment.item_kind.quote)
        )
    if assessment.purchase is not None:
        parts.append(
            "Purchase: "
            + _quoted(PURCHASE_WORDS[assessment.purchase.answer], assessment.purchase.quote)
        )
    voltage = assessment.voltage
    if voltage is None or voltage.answer == "none_stated":
        parts.append("Voltage: not in source")
    else:
        where = {
            "equipment": f"equipment, {assessment.voltage_band or 'band unknown'}",
            "site_or_system": "describes the site or system, not the equipment",
            "unclear": "not clear what it describes",
        }[voltage.answer]
        parts.append(f"Voltage: {_quoted(where, voltage.quote)}")
    for requirement in assessment.requirements:
        parts.append(
            f"{requirement.kind.replace('_', ' ').capitalize()}: {requirement.value} "
            f"(`{requirement.quote}`; English by Claude, numbers checked)"
        )
    if assessment.exclusions:
        parts.append("Excluded: " + "; ".join(assessment.exclusions))
    if assessment.not_verified:
        parts.append(f"{len(assessment.not_verified)} answer(s) not verified and ignored")
    return ". ".join(parts) + "."


def _reason(flag: Flag, assessment: Assessment) -> str:
    """The flag's text; a bidder restriction also says what it is, with its quote."""
    if flag is not Flag.BIDDER_RESTRICTION:
        return str(flag)
    stated = [
        f"{r.value} (`{r.quote}`)"
        for r in assessment.requirements
        if r.kind == "bidder_restriction"
    ]
    return f"{flag}: {'; '.join(stated)}" if stated else str(flag)


def decide(
    assessment: Assessment, hold: str | None = None, bidders: Sequence[str] = ()
) -> Decision:
    """`hold` is why the closing date needs a person (from shortlist.py), if it does.
    `bidders` are reasons from the fixed bidder rules (bidder_rules.py); they never exclude."""
    closes = assessment.notice.closes
    key = closes.day.isoformat() if closes else "9999-12-31"
    text = reasoning(assessment)
    if assessment.outcome is Outcome.NOT_ASSESSED:
        reasons = [f"not assessed: {assessment.detail}"]
        if hold:
            reasons.append(hold)
        reasons += bidders
        return Decision(assessment, Result.REVIEW, 0, tuple(reasons), text, key)
    if assessment.exclusions:
        return Decision(assessment, Result.NO_GO, 0, assessment.exclusions, text, key)

    reasons = [_reason(flag, assessment) for flag in assessment.flags]
    kind = assessment.item_kind.answer if assessment.item_kind else "unclear"
    if kind != "complete_equipment" and Flag.PART_OR_KIT not in assessment.flags:
        reasons.append("not shown to be complete equipment")
    purchase = assessment.purchase.answer if assessment.purchase else "unclear"
    if purchase not in DIRECT and Flag.THROUGH_CONTRACTOR not in assessment.flags:
        reasons.append("direct purchase not shown")
    if hold:
        reasons.append(hold)
    reasons += bidders
    result = Result.REVIEW if reasons else Result.GO
    return Decision(assessment, result, assessment.score, tuple(reasons), text, key)


def decide_all(
    assessments: Iterable[Assessment],
    holds: dict[int, str] | None = None,
    bidders: Callable[[Notice], Sequence[str]] | None = None,
) -> tuple[Decision, ...]:
    """`holds` maps a position in `assessments` to a closing-date hold. `bidders` gives the
    fixed bidder-rule reasons for a notice."""
    holds = holds or {}
    return tuple(
        decide(item, holds.get(index), bidders(item.notice) if bidders else ())
        for index, item in enumerate(assessments)
    )


def ordered(decisions: Sequence[Decision]) -> list[Decision]:
    """GO, then REVIEW, then NO-GO; higher score first, then earlier closing date."""
    return sorted(decisions, key=lambda d: (ORDER.index(d.result), -d.score, d.closes_sort_key))
