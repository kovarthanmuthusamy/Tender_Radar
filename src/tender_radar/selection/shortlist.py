"""Choose which notices to screen, by one fixed rule for every source.

The rule needs no history from earlier runs. Dates are judged in each source's time zone.

1. Cancelled and suspended notices are left out and counted.
2. With a closing time, a notice is open if that moment is after the run. With only a
   date, it is open if the date is after the run date.
3. A notice closing on the run date with no time, or with no closing date, is never
   counted as open. Those with a term match are listed for a manual check.
4. Every open notice with a term match is selected, with no limit on the number. All
   sources are ordered together: new before carried over, core before broader within
   each, then latest posted first.
5. Nothing open is dropped silently: whatever is not selected stays listed.
"""

import datetime as dt
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from enum import StrEnum

from tender_radar.core.notice import Notice, SourceDate, Status
from tender_radar.selection.search_terms import SearchTerms, TermMatch, Tier

SATURDAY = 5


class Label(StrEnum):
    NEW = "new"
    CARRIED_OVER = "carried over"


class Hold(StrEnum):
    """Why a matching notice needs a person to check it. Listed in this order."""

    ENDS_TODAY = "closes on the run date; no closing time given"
    NO_CLOSING_DATE = "no closing date given"


@dataclass(frozen=True)
class Window:
    """The dates the rule uses for one source, in its time zone."""

    run_day: dt.date
    new_since: dt.date


@dataclass(frozen=True)
class Candidate:
    """An open notice with a term match."""

    label: Label
    notice: Notice
    match: TermMatch


@dataclass(frozen=True)
class Unmatched:
    """An open notice with none of the terms. It may still contain equipment."""

    label: Label
    notice: Notice
    ignored: tuple[str, ...] = ()
    """Term hits an ignore rule dropped, with reasons."""


@dataclass(frozen=True)
class ManualCheck:
    reason: Hold
    notice: Notice
    match: TermMatch


@dataclass(frozen=True)
class Shortlist:
    """All counts and lists are of notices after repeated records are merged."""

    run_at: dt.datetime
    windows: Mapping[str, Window]
    selected: tuple[Candidate, ...]
    unmatched_open: tuple[Unmatched, ...]
    manual_check: tuple[ManualCheck, ...]
    unmatched_ends_today: int
    unmatched_no_closing_date: int
    closed: int
    cancelled: int
    suspended: int
    merged: int
    """How many records were merged into another one."""


def new_since(run_day: dt.date) -> dt.date:
    """The previous weekday. Holidays are ignored."""
    day = run_day - dt.timedelta(days=1)
    while day.weekday() >= SATURDAY:
        day -= dt.timedelta(days=1)
    return day


def _moment(posted: SourceDate) -> tuple[dt.date, dt.time]:
    return posted.day, posted.time or dt.time.min


def _latest(first: SourceDate | None, second: SourceDate | None) -> SourceDate | None:
    known = [posted for posted in (first, second) if posted is not None]
    return max(known, key=_moment, default=None)


def merge_repeats(notices: Iterable[Notice]) -> list[Notice]:
    """Merge records of one source that agree on everything that affects screening.

    Title, buyer, description, reference, status, closing date and closing time must all
    be identical, spacing included. All positions are kept, with the latest posted date.
    Notices without a closing date are never merged: too little shows they are the same.
    """
    merged: dict[object, Notice] = {}
    undated: list[Notice] = []
    for notice in sorted(notices, key=lambda item: (item.source_id, item.positions)):
        if notice.closes is None:
            undated.append(notice)
            continue
        key = (
            notice.source_id,
            notice.title,
            notice.buyer,
            notice.description,
            notice.reference,
            notice.status,
            notice.closes.day,
            notice.closes.time,
        )
        first = merged.get(key)
        if first is None:
            merged[key] = notice
        else:
            merged[key] = replace(
                first,
                positions=tuple(sorted(first.positions + notice.positions)),
                posted=_latest(first.posted, notice.posted),
            )
    return [*merged.values(), *undated]


def _latest_first(notice: Notice) -> tuple[int, int, int, str, str, tuple[int, ...]]:
    """A missing posted date sorts first, so it is never ranked down for being unknown."""
    if notice.posted is None:
        known, day, seconds = 0, 0, 0
    else:
        date, time = _moment(notice.posted)
        known, day = 1, -date.toordinal()
        seconds = -(time.hour * 3600 + time.minute * 60 + time.second)
    # Title, source and position break ties, so the same input gives the same order.
    return known, day, seconds, notice.title[0].value, notice.source_id, notice.positions


def label_of(notice: Notice, window: Window) -> Label:
    """New if posted since the previous weekday, or if the posting date is not given."""
    is_new = notice.posted is None or notice.posted.day >= window.new_since
    return Label.NEW if is_new else Label.CARRIED_OVER


def shortlist(
    notices: Iterable[Notice],
    terms: SearchTerms,
    zones: Mapping[str, dt.tzinfo],
    run_at: dt.datetime,
) -> Shortlist:
    """Sort every notice into: selected, open without a search term, a manual date check,
    or not open (closed, cancelled, suspended). `zones` gives each source's time zone."""
    if run_at.tzinfo is None:
        raise ValueError("run_at must include a timezone")
    # Each source's "today" is the run moment in its own time zone.
    windows = {}
    for source_id, zone in zones.items():
        run_day = run_at.astimezone(zone).date()
        windows[source_id] = Window(run_day, new_since(run_day))

    received = list(notices)
    unknown = sorted({notice.source_id for notice in received} - set(zones))
    if unknown:
        raise ValueError(f"no time zone for source: {', '.join(unknown)}")
    unique = merge_repeats(received)
    matches: list[Candidate] = []
    unmatched: list[Unmatched] = []
    manual: list[ManualCheck] = []
    ends_today = no_closing_date = closed = cancelled = suspended = 0
    for notice in unique:
        # 1. Not open: cancelled, suspended, or past its closing date and time.
        if notice.status is Status.CANCELLED:
            cancelled += 1
            continue
        if notice.status is Status.SUSPENDED:
            suspended += 1
            continue
        window = windows[notice.source_id]
        closes = notice.closes
        hold: Hold | None = None
        if closes is None:
            hold = Hold.NO_CLOSING_DATE
        elif closes.time is not None:
            zone = zones[notice.source_id]
            if dt.datetime.combine(closes.day, closes.time, tzinfo=zone) <= run_at:
                closed += 1
                continue
        elif closes.day < window.run_day:
            closed += 1
            continue
        elif closes.day == window.run_day:
            hold = Hold.ENDS_TODAY

        # 2. A date a person must check (no closing date, or closes today with no time):
        #    kept for a manual check if it matches, otherwise only counted.
        match, ignored = terms.check((*notice.title, *notice.description))
        if hold is not None:
            if match:
                manual.append(ManualCheck(hold, notice, match))
            elif hold is Hold.ENDS_TODAY:
                ends_today += 1
            else:
                no_closing_date += 1
            continue
        # 3. Open: selected if a search term matches, otherwise left for screening.
        label = label_of(notice, window)
        if match:
            matches.append(Candidate(label, notice, match))
        else:
            unmatched.append(Unmatched(label, notice, ignored))

    # Order: new before carried over, core terms before broader ones, latest first.
    matches.sort(
        key=lambda item: (
            item.label is not Label.NEW,
            item.match.tier is not Tier.CORE,
            _latest_first(item.notice),
        )
    )
    unmatched.sort(key=lambda item: (item.label is not Label.NEW, _latest_first(item.notice)))
    holds = list(Hold)
    manual.sort(
        key=lambda item: (
            holds.index(item.reason),
            item.match.tier is not Tier.CORE,
            _latest_first(item.notice),
        )
    )
    return Shortlist(
        run_at=run_at,
        windows=windows,
        selected=tuple(matches),
        unmatched_open=tuple(unmatched),
        manual_check=tuple(manual),
        unmatched_ends_today=ends_today,
        unmatched_no_closing_date=no_closing_date,
        closed=closed,
        cancelled=cancelled,
        suspended=suspended,
        merged=len(received) - len(unique),
    )
