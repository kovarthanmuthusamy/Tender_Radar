from dataclasses import replace
from datetime import UTC, datetime

import pytest

from synthetic import feed, record
from tender_radar.hk_gld import parse
from tender_radar.records import HKT, Status, Tender
from tender_radar.selection import Label, new_since, select

# 2026-11-30 is a Monday.
MONDAY_RUN = datetime(2026, 11, 30, 10, tzinfo=HKT)
BASE = parse(feed([record()])).tenders[0]


def tender(number: str, issued: datetime, **changes: object) -> Tender:
    return replace(BASE, tender_no=number, issued_at=issued, **changes)  # type: ignore[arg-type]


def at(day: int, hour: int = 0, minute: int = 0) -> datetime:
    return datetime(2026, 11, day, hour, minute, tzinfo=HKT)


@pytest.mark.parametrize(
    ("run_day", "expected_day"),
    [
        (30, 27),  # Monday reaches back to Friday
        (29, 27),  # Sunday
        (28, 27),  # Saturday
        (27, 26),  # Friday
        (24, 23),  # Tuesday
    ],
)
def test_new_starts_at_the_previous_weekday(run_day: int, expected_day: int) -> None:
    assert new_since(at(run_day, 10)) == at(expected_day)


def test_weekday_is_judged_in_hong_kong_time() -> None:
    # Sunday 20:00 UTC is already Monday in Hong Kong.
    assert new_since(datetime(2026, 11, 29, 20, tzinfo=UTC)) == at(27)


def test_new_boundary_is_inclusive() -> None:
    result = select([tender("A", at(27)), tender("B", at(26, 23, 59))], MONDAY_RUN)

    assert [(item.tender.tender_no, item.label) for item in result.selected] == [
        ("A", Label.NEW),
        ("B", Label.CARRIED_OVER),
    ]


def test_only_open_issued_tenders_are_selected() -> None:
    result = select(
        [
            tender("open", at(27)),
            tender("cancelled", at(27), status=Status.CANCELLED),
            tender("suspended", at(27), status=Status.SUSPENDED),
            tender("past", at(20), closes_at=at(29)),
            tender("closing-now", at(20), closes_at=MONDAY_RUN),
        ],
        MONDAY_RUN,
    )

    assert [item.tender.tender_no for item in result.selected] == ["open"]
    assert (result.cancelled, result.suspended, result.closed) == (1, 1, 2)


def test_order_is_new_first_then_latest_issue_then_number() -> None:
    tenders = [
        tender("old", at(13)),
        tender("older-but-listed-first", at(6)),
        tender("new-b", at(27, 9)),
        tender("new-a", at(27, 9)),
        tender("newest", at(30, 9)),
    ]
    expected = ["newest", "new-a", "new-b", "old", "older-but-listed-first"]

    for ordering in (tenders, tenders[::-1]):
        result = select(ordering, MONDAY_RUN)
        assert [item.tender.tender_no for item in result.selected] == expected


def test_limit_keeps_the_rest_visible() -> None:
    tenders = [tender(f"T{index:02}", at(20, index)) for index in range(23)]

    result = select(tenders, MONDAY_RUN)

    assert len(result.selected) == 20
    assert [item.tender.tender_no for item in result.not_screened] == ["T02", "T01", "T00"]


def test_fewer_than_the_limit_is_not_padded() -> None:
    result = select([tender("only", at(27))], MONDAY_RUN)

    assert len(result.selected) == 1
    assert result.not_screened == ()


def test_rejects_a_run_time_without_timezone() -> None:
    with pytest.raises(ValueError, match="timezone"):
        select([], datetime(2026, 11, 30, 10))  # noqa: DTZ001


def test_rejects_a_limit_below_one() -> None:
    with pytest.raises(ValueError, match="limit"):
        select([], MONDAY_RUN, limit=0)
