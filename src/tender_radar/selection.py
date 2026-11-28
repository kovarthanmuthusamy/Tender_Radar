"""Pick open tenders by a fixed rule that needs no history from earlier runs."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import StrEnum

from tender_radar.records import HKT, Status, Tender

DEFAULT_LIMIT = 20
SATURDAY = 5


class Label(StrEnum):
    NEW = "new"
    CARRIED_OVER = "carried over"


@dataclass(frozen=True)
class Selected:
    label: Label
    tender: Tender


@dataclass(frozen=True)
class Selection:
    run_at: datetime
    new_since: datetime
    selected: tuple[Selected, ...]
    not_screened: tuple[Selected, ...]
    """Open tenders left out by the limit. They must stay visible."""
    cancelled: int
    suspended: int
    closed: int


def new_since(run_at: datetime) -> datetime:
    """Midnight in Hong Kong at the start of the previous weekday. Holidays are ignored."""
    day: date = run_at.astimezone(HKT).date() - timedelta(days=1)
    while day.weekday() >= SATURDAY:
        day -= timedelta(days=1)
    return datetime.combine(day, time.min, tzinfo=HKT)


def select(tenders: Iterable[Tender], run_at: datetime, limit: int = DEFAULT_LIMIT) -> Selection:
    """New tenders first, then older open ones. Each group is ordered by latest issue time."""
    if run_at.tzinfo is None:
        raise ValueError("run_at must include a timezone")
    if limit < 1:
        raise ValueError("limit must be at least 1")
    cutoff = new_since(run_at)
    open_tenders: list[Selected] = []
    cancelled = suspended = closed = 0
    for tender in tenders:
        if tender.status is Status.CANCELLED:
            cancelled += 1
        elif tender.status is Status.SUSPENDED:
            suspended += 1
        elif tender.closes_at <= run_at:
            closed += 1
        else:
            label = Label.NEW if tender.issued_at >= cutoff else Label.CARRIED_OVER
            open_tenders.append(Selected(label, tender))
    # The tender number breaks ties so that the same input always gives the same order.
    open_tenders.sort(key=lambda item: item.tender.tender_no)
    open_tenders.sort(key=lambda item: item.tender.issued_at, reverse=True)
    open_tenders.sort(key=lambda item: item.label is not Label.NEW)
    return Selection(
        run_at=run_at,
        new_since=cutoff,
        selected=tuple(open_tenders[:limit]),
        not_screened=tuple(open_tenders[limit:]),
        cancelled=cancelled,
        suspended=suspended,
        closed=closed,
    )
