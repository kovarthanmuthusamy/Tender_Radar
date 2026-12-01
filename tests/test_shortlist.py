"""SYNTHETIC TEST DATA. None of these notices, buyers or sources is real."""

import datetime as dt
from itertools import count

import pytest

from tender_radar.core.notice import Link, LinkKind, Notice, SourceDate, SourceText, Status
from tender_radar.selection.search_terms import LanguageTerms, SearchTerms
from tender_radar.selection.shortlist import Hold, Label, Shortlist, new_since, shortlist

TERMS = SearchTerms(
    {
        "ko": LanguageTerms(core=("분전반",), broader=("차단기",)),
        "en": LanguageTerms(core=("switchgear",), broader=()),
    }
)
KST = dt.timezone(dt.timedelta(hours=9))
HKT = dt.timezone(dt.timedelta(hours=8))
ZONES = {"east": KST, "west": HKT}
# 2026-11-30 is a Monday.
MONDAY_RUN = dt.datetime(2026, 11, 30, 10, tzinfo=KST)
POSITIONS = count(1)


def day(number: int) -> dt.date:
    return dt.date(2026, 11, number)


def moment(on: dt.date, at: dt.time | None = None, field: str = "date") -> SourceDate:
    return SourceDate(field, f"{on} {at or ''}".strip(), on, at)


def text(value: str, language: str | None = "ko", field: str = "title") -> SourceText:
    return SourceText(field, language, value)


def notice(
    title: str,
    posted: dt.date | None = dt.date(2026, 11, 27),
    closes: dt.date | None = dt.date(2026, 12, 15),
    *,
    posted_time: dt.time | None = None,
    closes_time: dt.time | None = None,
    source: str = "east",
    buyer: str = "합성 기관",
    description: tuple[SourceText, ...] = (),
    details: tuple[SourceText, ...] = (),
    reference: str | None = None,
    status: Status | None = None,
    position: int | None = None,
) -> Notice:
    return Notice(
        source_id=source,
        positions=(position if position is not None else next(POSITIONS),),
        title=(text(title),),
        buyer=(text(buyer, field="buyer"),),
        link=Link("https://example.invalid/list", LinkKind.LIST),
        description=description,
        details=details,
        reference=text(reference, None, "number") if reference else None,
        posted=moment(posted, posted_time, "posted") if posted else None,
        closes=moment(closes, closes_time, "closes") if closes else None,
        status=status,
    )


def run(notices: list[Notice], at: dt.datetime = MONDAY_RUN) -> Shortlist:
    return shortlist(notices, TERMS, ZONES, at)


def titles(result: Shortlist) -> list[str]:
    return [item.notice.title[0].value for item in result.selected]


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


def test_dates_are_judged_in_each_sources_time_zone() -> None:
    # 15:30 UTC on the 28th is already the 29th in the east, still the 28th in the west.
    result = run(
        [
            notice("분전반 east", closes=day(28), source="east"),
            notice("분전반 west", closes=day(28), source="west"),
        ],
        at=dt.datetime(2026, 11, 28, 15, 30, tzinfo=dt.UTC),
    )

    assert (result.windows["east"].run_day, result.windows["west"].run_day) == (day(29), day(28))
    assert result.closed == 1
    assert [item.notice.source_id for item in result.manual_check] == ["west"]


def test_with_a_date_only_a_notice_is_open_after_the_run_date() -> None:
    result = run(
        [
            notice("분전반 open", closes=dt.date(2026, 12, 1)),
            notice("분전반 today", closes=day(30)),
            notice("분전반 no date", closes=None),
            notice("분전반 past", closes=day(29)),
            notice("other today", closes=day(30)),
            notice("other no date", closes=None),
        ]
    )

    assert titles(result) == ["분전반 open"]
    assert [(item.reason, item.notice.title[0].value) for item in result.manual_check] == [
        (Hold.ENDS_TODAY, "분전반 today"),
        (Hold.NO_CLOSING_DATE, "분전반 no date"),
    ]
    assert (result.closed, result.unmatched_ends_today, result.unmatched_no_closing_date) == (
        1,
        1,
        1,
    )


def test_with_a_closing_time_a_notice_is_open_until_that_moment() -> None:
    result = run(
        [
            notice("분전반 later", closes=day(30), closes_time=dt.time(10, 1)),
            notice("분전반 now", closes=day(30), closes_time=dt.time(10, 0)),
            notice("분전반 earlier", closes=day(30), closes_time=dt.time(9, 59)),
        ]
    )

    assert titles(result) == ["분전반 later"]
    assert result.closed == 2
    assert result.manual_check == ()


def test_a_closing_time_is_read_in_the_sources_time_zone() -> None:
    # 10:00 in the east is 09:00 in the west, so 09:30 western time is still ahead.
    result = run([notice("분전반", closes=day(30), closes_time=dt.time(9, 30), source="west")])

    assert titles(result) == ["분전반"]


def test_cancelled_and_suspended_notices_are_left_out_and_counted() -> None:
    result = run(
        [
            notice("분전반 issued", status=Status.ISSUED),
            notice("분전반 unstated", status=None),
            notice("분전반 cancelled", status=Status.CANCELLED),
            notice("분전반 suspended", status=Status.SUSPENDED),
        ]
    )

    assert titles(result) == ["분전반 issued", "분전반 unstated"]
    assert (result.cancelled, result.suspended) == (1, 1)


def test_new_boundary_is_inclusive() -> None:
    result = run([notice("분전반 A", posted=day(27)), notice("분전반 B", posted=day(26))])

    assert [(item.notice.title[0].value, item.label) for item in result.selected] == [
        ("분전반 A", Label.NEW),
        ("분전반 B", Label.CARRIED_OVER),
    ]


def test_a_notice_without_a_posted_date_is_new_and_not_ranked_down() -> None:
    result = run([notice("분전반 dated", posted=day(30)), notice("분전반 undated", posted=None)])

    assert titles(result) == ["분전반 undated", "분전반 dated"]
    assert {item.label for item in result.selected} == {Label.NEW}


def test_order_is_new_then_core_then_latest_posted_then_title() -> None:
    notices = [
        notice("분전반 old", posted=day(10)),
        notice("차단기 old but later", posted=day(26)),
        notice("차단기 new", posted=day(30)),
        notice("분전반 new B", posted=day(27), posted_time=dt.time(9)),
        notice("분전반 new A", posted=day(27), posted_time=dt.time(9)),
        notice("분전반 new, later that day", posted=day(27), posted_time=dt.time(15)),
        notice("분전반 older", posted=day(5)),
    ]
    expected = [
        "분전반 new, later that day",
        "분전반 new A",
        "분전반 new B",
        "차단기 new",  # new broader still comes before carried-over core
        "분전반 old",
        "분전반 older",
        "차단기 old but later",
    ]

    for ordering in (notices, notices[::-1]):
        assert titles(run(ordering)) == expected


def test_terms_are_checked_in_the_description_but_not_in_other_details() -> None:
    result = run(
        [
            notice("in description", description=(text("LV switchgear", "en", "quantity"),)),
            notice("only in details", details=(text("LV switchgear", "en", "delivery"),)),
        ]
    )

    assert titles(result) == ["in description"]
    assert [(hit.term, hit.field) for hit in result.selected[0].match.hits] == [
        ("switchgear", "quantity")
    ]
    assert [item.notice.title[0].value for item in result.unmatched_open] == ["only in details"]


def test_notices_without_a_term_are_never_selected_but_stay_listed() -> None:
    result = run([notice("분전반"), notice("other old", posted=day(5)), notice("other new")])

    assert titles(result) == ["분전반"]
    assert [(item.notice.title[0].value, item.label) for item in result.unmatched_open] == [
        ("other new", Label.NEW),
        ("other old", Label.CARRIED_OVER),
    ]


def test_every_match_from_every_source_is_selected_however_many() -> None:
    expected = [f"분전반 {index:03}" for index in range(150)]
    notices = [
        notice(title, source="east" if index % 2 else "west")
        for index, title in enumerate(expected)
    ]

    result = run([*notices, notice("other")])

    assert titles(result) == expected
    assert {item.notice.source_id for item in result.selected} == {"east", "west"}
    assert [item.notice.title[0].value for item in result.unmatched_open] == ["other"]


def test_identical_records_are_merged_and_keep_every_position() -> None:
    result = run(
        [
            notice("분전반", posted=day(27), position=9),
            notice("분전반", posted=day(10), position=4),
        ]
    )

    (only,) = result.selected
    assert only.notice.positions == (4, 9)
    assert only.notice.posted is not None
    assert only.notice.posted.day == day(27)
    assert only.label is Label.NEW
    assert result.merged == 1


@pytest.mark.parametrize(
    "other",
    [
        notice("분전반  A"),
        notice("분전반 A", buyer="다른 합성 기관"),
        notice("분전반 A", closes=dt.date(2026, 12, 16)),
        notice("분전반 A", closes_time=dt.time(12)),
        notice("분전반 A", reference="N-2"),
        notice("분전반 A", description=(text("추가 설명", field="description"),)),
        notice("분전반 A", status=Status.ISSUED),
        notice("분전반 A", source="west"),
    ],
)
def test_records_that_differ_are_not_merged(other: Notice) -> None:
    result = run([notice("분전반 A"), other])

    assert len(result.selected) == 2
    assert result.merged == 0


def test_records_without_a_closing_date_are_never_merged() -> None:
    result = run(
        [
            notice("분전반", closes=None, position=4),
            notice("분전반", closes=None, position=9),
            notice("other", closes=None, position=5),
            notice("other", closes=None, position=6),
        ]
    )

    assert sorted(item.notice.positions for item in result.manual_check) == [(4,), (9,)]
    assert result.unmatched_no_closing_date == 2
    assert result.merged == 0


def test_rejects_a_notice_from_a_source_without_a_time_zone() -> None:
    with pytest.raises(ValueError, match="no time zone"):
        run([notice("분전반", source="unlisted")])


def test_rejects_a_run_time_without_timezone() -> None:
    with pytest.raises(ValueError, match="timezone"):
        run([], at=dt.datetime(2026, 11, 30, 10))  # noqa: DTZ001


@pytest.mark.parametrize("missing", ["positions", "title", "buyer"])
def test_a_notice_needs_a_position_a_title_and_a_buyer(missing: str) -> None:
    fields: dict[str, object] = {
        "positions": (1,),
        "title": (text("제목"),),
        "buyer": (text("기관"),),
    }
    fields[missing] = ()

    with pytest.raises(ValueError, match="needs"):
        Notice(
            source_id="east",
            link=Link("https://example.invalid", LinkKind.LIST),
            **fields,  # type: ignore[arg-type]
        )


def test_a_notice_whose_only_hit_was_ignored_stays_listed_with_the_reason() -> None:
    from tender_radar.selection.search_terms import IgnoreRule

    terms = SearchTerms(
        {
            "ko": LanguageTerms(
                core=("분전반",), broader=("GIS",), ignore={"GIS": IgnoreRule(("DB",))}
            )
        }
    )
    result = shortlist([notice("합성 GIS DB 구축")], terms, ZONES, MONDAY_RUN)

    assert result.selected == ()
    (item,) = result.unmatched_open
    assert item.ignored == ("GIS: ignored because the text has 'DB' (title)",)
