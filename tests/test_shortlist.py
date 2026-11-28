"""SYNTHETIC TEST DATA. None of these notices or buyers is real."""

from datetime import UTC, date, datetime
from itertools import count

import pytest

from tender_radar.notices import KST, Notice
from tender_radar.shortlist import Hold, Label, Shortlist, new_since, shortlist
from tender_radar.title_terms import TitleTerms

TERMS = TitleTerms(core=("분전반",), broader=("차단기",))
# 2026-11-30 is a Monday.
MONDAY_RUN = datetime(2026, 11, 30, 10, tzinfo=KST)
ROWS = count(1)


def day(number: int) -> date:
    return date(2026, 11, number)


def notice(
    title: str,
    registered: int = 27,
    ends: date | None = date(2026, 12, 15),
    row: int | None = None,
    buyer: str = "합성 기관",
) -> Notice:
    return Notice(
        source_id="synthetic",
        rows=(row if row is not None else next(ROWS),),
        title=title,
        buyer=buyer,
        registered_on=day(registered),
        ends_on=ends,
        end_date_text=ends.strftime("%Y.%m.%d") if ends else " ",
    )


def titles(result: Shortlist) -> list[str]:
    return [item.notice.title for item in result.selected]


@pytest.mark.parametrize(
    ("run_day", "expected"),
    [
        (30, 27),  # Monday reaches back to Friday
        (29, 27),  # Sunday
        (28, 27),  # Saturday
        (27, 26),  # Friday
        (24, 23),  # Tuesday
    ],
)
def test_new_starts_at_the_previous_weekday(run_day: int, expected: int) -> None:
    assert new_since(day(run_day)) == day(expected)


def test_the_run_date_is_judged_in_korea_time() -> None:
    # 28 November 17:00 UTC is already 29 November in Korea.
    result = shortlist([], TERMS, datetime(2026, 11, 28, 17, tzinfo=UTC))

    assert result.run_day == day(29)


def test_only_end_dates_after_the_run_date_are_open() -> None:
    result = shortlist(
        [
            notice("분전반 open", ends=date(2026, 12, 1)),
            notice("분전반 today", ends=day(30)),
            notice("분전반 no date", ends=None),
            notice("분전반 past", ends=day(29)),
            notice("other today", ends=day(30)),
            notice("other no date", ends=None),
        ],
        TERMS,
        MONDAY_RUN,
    )

    assert titles(result) == ["분전반 open"]
    assert [(item.reason, item.notice.title) for item in result.manual_check] == [
        (Hold.ENDS_TODAY, "분전반 today"),
        (Hold.NO_END_DATE, "분전반 no date"),
    ]
    assert (result.closed, result.unmatched_ends_today, result.unmatched_no_end_date) == (1, 1, 1)


def test_new_boundary_is_inclusive() -> None:
    result = shortlist(
        [notice("분전반 A", registered=27), notice("분전반 B", registered=26)], TERMS, MONDAY_RUN
    )

    assert [(item.notice.title, item.label) for item in result.selected] == [
        ("분전반 A", Label.NEW),
        ("분전반 B", Label.CARRIED_OVER),
    ]


def test_order_is_new_then_core_then_latest_registration_then_title() -> None:
    notices = [
        notice("분전반 old", registered=10),
        notice("차단기 old but later", registered=26),
        notice("차단기 new", registered=30),
        notice("분전반 new B", registered=27),
        notice("분전반 new A", registered=27),
        notice("분전반 older", registered=5),
    ]
    expected = [
        "분전반 new A",
        "분전반 new B",
        "차단기 new",  # new broader still comes before carried-over core
        "분전반 old",
        "분전반 older",
        "차단기 old but later",
    ]

    for ordering in (notices, notices[::-1]):
        assert titles(shortlist(ordering, TERMS, MONDAY_RUN)) == expected


def test_notices_without_a_term_are_never_selected_but_stay_listed() -> None:
    result = shortlist(
        [notice("분전반"), notice("other old", registered=5), notice("other new")],
        TERMS,
        MONDAY_RUN,
    )

    assert titles(result) == ["분전반"]
    assert [(item.notice.title, item.label) for item in result.unmatched_open] == [
        ("other new", Label.NEW),
        ("other old", Label.CARRIED_OVER),
    ]


def test_matches_beyond_the_limit_stay_listed() -> None:
    notices = [notice(f"분전반 {index:02}") for index in range(23)]

    result = shortlist(notices, TERMS, MONDAY_RUN)

    assert len(result.selected) == 20
    assert [item.notice.title for item in result.over_limit] == [
        "분전반 20",
        "분전반 21",
        "분전반 22",
    ]


def test_identical_rows_are_merged_and_keep_every_row_number() -> None:
    result = shortlist(
        [
            notice("분전반", registered=27, row=9),
            notice("분전반", registered=10, row=4),
        ],
        TERMS,
        MONDAY_RUN,
    )

    (only,) = result.selected
    assert only.notice.rows == (4, 9)
    assert only.notice.registered_on == day(27)
    assert only.label is Label.NEW
    assert result.repeated_rows == 1


def test_rows_without_an_end_date_are_never_merged() -> None:
    result = shortlist(
        [
            notice("분전반", ends=None, row=4),
            notice("분전반", ends=None, row=9),
            notice("other", ends=None, row=5),
            notice("other", ends=None, row=6),
        ],
        TERMS,
        MONDAY_RUN,
    )

    assert sorted(item.notice.rows for item in result.manual_check) == [(4,), (9,)]
    assert result.unmatched_no_end_date == 2
    assert result.repeated_rows == 0


@pytest.mark.parametrize(
    "other",
    [
        notice("분전반  A"),
        notice("분전반 A", buyer="다른 합성 기관"),
        notice("분전반 A", ends=date(2026, 12, 16)),
    ],
)
def test_rows_that_differ_are_not_merged(other: Notice) -> None:
    result = shortlist([notice("분전반 A"), other], TERMS, MONDAY_RUN)

    assert len(result.selected) == 2
    assert result.repeated_rows == 0


def test_rejects_a_run_time_without_timezone() -> None:
    with pytest.raises(ValueError, match="timezone"):
        shortlist([], TERMS, datetime(2026, 11, 30, 10))  # noqa: DTZ001


def test_rejects_a_limit_below_one() -> None:
    with pytest.raises(ValueError, match="limit"):
        shortlist([], TERMS, MONDAY_RUN, limit=0)
