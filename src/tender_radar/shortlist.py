"""Choose which notices to screen, by a fixed rule that needs no history from earlier runs.

1. A notice is open if its end date is after the run date in Korea.
2. Notices ending on the run date, or with no end date, are never counted as open,
   because no closing time is given. Those with a title match are listed for a manual check.
3. Only open notices with a title match are selected: new before carried over, core
   before broader within each, then latest registration first.
4. Nothing open is dropped silently: whatever is not selected stays listed.
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from enum import StrEnum

from tender_radar.notices import KST, Notice
from tender_radar.title_terms import Tier, TitleMatch, TitleTerms

DEFAULT_LIMIT = 20
SATURDAY = 5


class Label(StrEnum):
    NEW = "new"
    CARRIED_OVER = "carried over"


class Hold(StrEnum):
    """Why a matching notice needs a person to check it. Listed in this order."""

    ENDS_TODAY = "ends on the run date; no closing time given"
    NO_END_DATE = "no end date given"


@dataclass(frozen=True)
class Candidate:
    """An open notice with a title match."""

    label: Label
    notice: Notice
    match: TitleMatch


@dataclass(frozen=True)
class Unmatched:
    """An open notice whose title has none of the terms. It may still contain equipment."""

    label: Label
    notice: Notice


@dataclass(frozen=True)
class ManualCheck:
    reason: Hold
    notice: Notice
    match: TitleMatch


@dataclass(frozen=True)
class Shortlist:
    """All counts and lists are of notices after repeated rows are merged."""

    run_at: datetime
    run_day: date
    new_since: date
    selected: tuple[Candidate, ...]
    over_limit: tuple[Candidate, ...]
    unmatched_open: tuple[Unmatched, ...]
    manual_check: tuple[ManualCheck, ...]
    unmatched_ends_today: int
    unmatched_no_end_date: int
    closed: int
    repeated_rows: int
    """How many rows were merged into another one."""


def new_since(run_day: date) -> date:
    """The previous weekday. Holidays are ignored."""
    day = run_day - timedelta(days=1)
    while day.weekday() >= SATURDAY:
        day -= timedelta(days=1)
    return day


def merge_repeats(notices: Iterable[Notice]) -> list[Notice]:
    """Merge notices with exactly the same title, buyer and end date.

    All row numbers are kept, with the latest registration date. Titles that differ
    in any character, spacing included, stay separate. Notices without an end date are
    never merged: title and buyer alone are too little to call two rows the same notice.
    """
    merged: dict[tuple[str, str, date], Notice] = {}
    undated: list[Notice] = []
    for notice in sorted(notices, key=lambda item: item.rows):
        if notice.ends_on is None:
            undated.append(notice)
            continue
        key = (notice.title, notice.buyer, notice.ends_on)
        first = merged.get(key)
        if first is None:
            merged[key] = notice
        else:
            merged[key] = replace(
                first,
                rows=tuple(sorted(first.rows + notice.rows)),
                registered_on=max(first.registered_on, notice.registered_on),
            )
    return [*merged.values(), *undated]


def _newest_first(notice: Notice) -> tuple[int, str, tuple[int, ...]]:
    # Title and row numbers break ties, so the same input always gives the same order.
    return (-notice.registered_on.toordinal(), notice.title, notice.rows)


def shortlist(
    notices: Iterable[Notice],
    terms: TitleTerms,
    run_at: datetime,
    limit: int = DEFAULT_LIMIT,
) -> Shortlist:
    if run_at.tzinfo is None:
        raise ValueError("run_at must include a timezone")
    if limit < 1:
        raise ValueError("limit must be at least 1")
    run_day = run_at.astimezone(KST).date()
    cutoff = new_since(run_day)

    received = list(notices)
    unique = merge_repeats(received)
    matches: list[Candidate] = []
    unmatched: list[Unmatched] = []
    manual: list[ManualCheck] = []
    ends_today = no_end_date = closed = 0
    for notice in unique:
        match = terms.match(notice.title)
        if notice.ends_on is None:
            if match:
                manual.append(ManualCheck(Hold.NO_END_DATE, notice, match))
            else:
                no_end_date += 1
        elif notice.ends_on < run_day:
            closed += 1
        elif notice.ends_on == run_day:
            if match:
                manual.append(ManualCheck(Hold.ENDS_TODAY, notice, match))
            else:
                ends_today += 1
        else:
            label = Label.NEW if notice.registered_on >= cutoff else Label.CARRIED_OVER
            if match:
                matches.append(Candidate(label, notice, match))
            else:
                unmatched.append(Unmatched(label, notice))

    matches.sort(
        key=lambda item: (
            item.label is not Label.NEW,
            item.match.tier is not Tier.CORE,
            _newest_first(item.notice),
        )
    )
    unmatched.sort(key=lambda item: (item.label is not Label.NEW, _newest_first(item.notice)))
    holds = list(Hold)
    manual.sort(
        key=lambda item: (
            holds.index(item.reason),
            item.match.tier is not Tier.CORE,
            _newest_first(item.notice),
        )
    )
    return Shortlist(
        run_at=run_at,
        run_day=run_day,
        new_since=cutoff,
        selected=tuple(matches[:limit]),
        over_limit=tuple(matches[limit:]),
        unmatched_open=tuple(unmatched),
        manual_check=tuple(manual),
        unmatched_ends_today=ends_today,
        unmatched_no_end_date=no_end_date,
        closed=closed,
        repeated_rows=len(received) - len(unique),
    )
