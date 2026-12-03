"""GO, REVIEW or NO-GO, decided by fixed rules from checked facts. Claude decides nothing here.

MING Labs' rule (docs/answers for question.txt, item 3): the agent says no-go on its own only
if bidding has closed or nothing in scope is being bought; everything else goes to the
account manager. Closed notices never reach this step (shortlist.py leaves them out), so
NO-GO here always means a checked exclusion.
"""

import dataclasses
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from enum import IntEnum, StrEnum

from tender_radar.assess.assessment import Assessment, Flag, Outcome, Scope
from tender_radar.core.notice import Notice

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
# Claude's English for a quoted value. Its numbers are checked against the quote, its words are
# not, so the quote is the fact and the English only a translation. "MT" (machine translation)
# is explained once at the top of the report (output/report.py, MT_KEY).
ENGLISH = "MT"
# Shown instead of Claude's English when that English had a number that is not in the quote.
NO_ENGLISH = "MT not shown: it had numbers not in the quote"


def english(value: str | None) -> str:
    """Claude's checked English with its label, or why it is not shown."""
    return f"{ENGLISH}: {value}" if value is not None else NO_ENGLISH


class Fit(IntEnum):
    """The fit score: a class decided by code from checked facts, not points."""

    NOT_RATED = -1
    NONE = 0
    WEAK = 1
    POSSIBLE = 2
    STRONG = 3

    @property
    def label(self) -> str:
        return FIT_LABELS[self]


FIT_LABELS = {
    Fit.NOT_RATED: "not rated: Claude could not assess it",
    Fit.NONE: "none: NO-GO",
    Fit.WEAK: "weak: no in-scope equipment named",
    Fit.POSSIBLE: "possible: may fit; see why not GO",
    Fit.STRONG: "strong: in-scope equipment bought directly; no doubt found in the text",
}


@dataclass(frozen=True)
class Decision:
    """The result for one tender, decided by code, with its reasons."""

    assessment: Assessment
    result: Result
    fit: Fit
    reasons: tuple[str, ...]
    """Why the result is REVIEW or NO-GO. Empty for GO."""
    reasoning: str
    """Written by code from checked facts only."""
    closes_sort_key: str = "9999-12-31"
    days_left: int | None = None
    """Days from the source's run day to the closing date, if the closing date is known."""
    eligibility: tuple[str, ...] = ()
    """Notes on who may bid for this buyer, from config/bidder_rules.toml. Not a decision."""

    def __post_init__(self) -> None:
        # Every REVIEW and NO-GO must say why; a GO must have no doubt left.
        if (self.result is Result.GO) == bool(self.reasons):
            raise ValueError(f"{self.result} with reasons {self.reasons!r}")


def _quoted(answer: str, quote: str) -> str:
    return f"{answer} (`{quote}`)" if quote else answer


def reasoning(assessment: Assessment, with_requirements: bool = True) -> str:
    """The reasoning text: each checked fact with its quote, and what is not in source.

    `with_requirements=False` leaves out the title requirements, for a report card that
    shows them in their own lines."""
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
    for requirement in assessment.requirements if with_requirements else ():
        parts.append(
            f"{requirement.kind.replace('_', ' ').capitalize()}: `{requirement.quote}` "
            f"({english(requirement.value)})"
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
        f"`{r.quote}` ({english(r.value)})"
        for r in assessment.requirements
        if r.kind == "bidder_limit"
    ]
    return f"{flag}: {'; '.join(stated)}" if stated else str(flag)


def decide(
    assessment: Assessment,
    hold: str | None = None,
    bidders: Sequence[str] = (),
    core_term: str | None = None,
    days_left: int | None = None,
    short_notice_days: int | None = None,
) -> Decision:
    """`hold` is why the closing date needs a person (from shortlist.py), if it does.
    `bidders` are reasons from the fixed bidder rules (bidder_rules.py); they never exclude.
    `core_term` is a core product search term found in the notice, if any: Claude's reading
    alone may then not make it NO-GO, because a label, a service reading or a voltage may be
    wrong or describe something else in the title.
    `days_left` below `short_notice_days` adds a REVIEW reason: there may be no time to bid.
    A closing-date hold already says it, so the reason is not added twice."""
    closes = assessment.notice.closes
    key = closes.day.isoformat() if closes else "9999-12-31"
    text = reasoning(assessment)
    late: list[str] = []
    if days_left is not None and short_notice_days and days_left < short_notice_days and not hold:
        days = f"{days_left} day{'' if days_left == 1 else 's'}"
        late.append(f"closes in {days}; check that a bid can be prepared in time")

    def made(result: Result, fit: Fit, reasons: Sequence[str]) -> Decision:
        return Decision(assessment, result, fit, tuple(reasons), text, key, days_left)

    # 1. Claude could not assess it: REVIEW, never NO-GO, because nothing was checked.
    if assessment.outcome is Outcome.NOT_ASSESSED:
        reasons = [f"not assessed: {assessment.detail}"]
        if hold:
            reasons.append(hold)
        reasons += [*bidders, *late]
        return made(Result.REVIEW, Fit.NOT_RATED, reasons)
    # 2. A checked reason that nothing in scope is bought: NO-GO. But if the title has a core
    #    product search term, Claude's reading alone is not enough, unless the reason is firm
    #    (a supervision service): then it is REVIEW with the reason stated.
    if assessment.exclusions and (not core_term or assessment.firm):
        return made(Result.NO_GO, Fit.NONE, assessment.exclusions)
    if assessment.exclusions:
        doubt = (
            f"Claude's reading would make it NO-GO ({'; '.join(assessment.exclusions)}), "
            f"but the text has the product search term `{core_term}`; check it"
        )
        flags = [_reason(flag, assessment) for flag in assessment.flags]
        reasons = [doubt, *flags, *([hold] if hold else []), *bidders, *late]
        return made(Result.REVIEW, Fit.POSSIBLE, reasons)

    # 3. Any doubt makes it REVIEW. GO needs complete in-scope equipment, bought directly,
    #    with no doubt, no date hold, no bidder rule and enough time to bid.
    reasons = [_reason(flag, assessment) for flag in assessment.flags]
    kind = assessment.item_kind.answer if assessment.item_kind else "unclear"
    if kind != "complete_equipment" and Flag.PART_OR_KIT not in assessment.flags:
        reasons.append("not shown to be complete equipment")
    purchase = assessment.purchase.answer if assessment.purchase else "unclear"
    if purchase not in DIRECT and Flag.THROUGH_CONTRACTOR not in assessment.flags:
        reasons.append("direct purchase not shown")
    if hold:
        reasons.append(hold)
    reasons += [*bidders, *late]
    if not reasons:
        return made(Result.GO, Fit.STRONG, ())
    fit = Fit.WEAK if assessment.scope is Scope.NONE else Fit.POSSIBLE
    return made(Result.REVIEW, fit, reasons)


def decide_all(
    assessments: Iterable[Assessment],
    holds: dict[int, str] | None = None,
    bidders: Callable[[Notice], Sequence[str]] | None = None,
    core_terms: Callable[[Notice], str | None] | None = None,
    days_left: Callable[[Notice], int | None] | None = None,
    short_notice_days: int | None = None,
    eligibility: Callable[[Notice], Sequence[str]] | None = None,
) -> tuple[Decision, ...]:
    """`holds` maps a position in `assessments` to a closing-date hold. `bidders` gives the
    fixed bidder-rule reasons for a notice, `core_terms` a core search term found in it,
    `days_left` the days until it closes, and `eligibility` notes on who may bid."""
    holds = holds or {}
    decisions = []
    for index, item in enumerate(assessments):
        decision = decide(
            item,
            holds.get(index),
            bidders(item.notice) if bidders else (),
            core_terms(item.notice) if core_terms else None,
            days_left(item.notice) if days_left else None,
            short_notice_days,
        )
        notes = tuple(eligibility(item.notice)) if eligibility else ()
        decisions.append(dataclasses.replace(decision, eligibility=notes))
    return tuple(decisions)


def ordered(decisions: Sequence[Decision]) -> list[Decision]:
    """GO, then REVIEW, then NO-GO; higher fit class first, then earlier closing date."""
    return sorted(decisions, key=lambda d: (ORDER.index(d.result), -d.fit, d.closes_sort_key))
