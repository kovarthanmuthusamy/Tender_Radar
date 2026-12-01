"""All tender data here is SYNTHETIC."""

import datetime as dt
import json
from pathlib import Path

import pytest

from synthetic import KR_COLUMNS, FakeSite, bid_csv, kr_row
from tender_radar.collect.sources.kr_alio import CSV_URL, LIST_URL, KrAlio, parse
from tender_radar.collect.sources.registry import SOURCES
from tender_radar.core.errors import FeedError
from tender_radar.core.notice import Link, LinkKind, Notice, SourceDate, SourceText


def only(row: tuple[str, str, str, str]) -> Notice:
    (notice,) = parse(bid_csv([row])).notices
    return notice


def test_copies_the_four_columns_with_their_names() -> None:
    notice = only(kr_row())

    assert notice.source_id == "kr-alio"
    assert notice.title == (SourceText("제목", "ko", "합성 시험용 분전반 구매"),)
    assert notice.buyer == (SourceText("기관명", "ko", "합성 시험기관"),)
    assert notice.posted == SourceDate("등록일", "2000.01.07", dt.date(2000, 1, 7), None)
    assert notice.closes == SourceDate("입찰종료일", "2999.01.01", dt.date(2999, 1, 1), None)


def test_what_the_file_does_not_give_is_left_empty() -> None:
    result = parse(bid_csv([kr_row()]))
    (notice,) = result.notices

    assert notice.link == Link(LIST_URL, LinkKind.LIST)
    assert (notice.description, notice.details) == ((), ())
    assert (notice.reference, notice.status) == (None, None)
    assert result.generated_at is None


@pytest.mark.parametrize("written", ["2999.01.31", "29990131", "2999-01-31"])
def test_each_date_format_is_read_and_kept_as_written(written: str) -> None:
    notice = only(kr_row(closes=written))

    assert notice.closes == SourceDate("입찰종료일", written, dt.date(2999, 1, 31), None)


def test_a_blank_date_is_not_filled_in() -> None:
    # The source writes a blank end date as a single space.
    notice = only(kr_row(closes=" ", posted=" "))

    assert (notice.closes, notice.posted) == (None, None)


def test_only_the_spaces_around_a_value_are_removed() -> None:
    notice = only(kr_row(title="  합성  시험용 분전반\t"))

    assert notice.title[0].value == "합성  시험용 분전반"


@pytest.mark.parametrize("title", ['"합성 배전반', '합성 "시험" 배전반', '"합성"'])
def test_a_quote_mark_is_part_of_the_text_and_never_joins_rows(title: str) -> None:
    result = parse(bid_csv([kr_row(title=title), kr_row(title="합성 둘째 행")]))

    assert [notice.title[0].value for notice in result.notices] == [title, "합성 둘째 행"]


def test_position_is_the_row_below_the_header_counting_rejected_rows() -> None:
    body = bid_csv([kr_row(), kr_row(title=" "), kr_row(title="합성 셋째 행")])

    result = parse(body)

    assert [notice.positions for notice in result.notices] == [(1,), (3,)]
    assert [(error.position, error.reference) for error in result.errors] == [(2, "")]
    # So a row can be found in the saved file: its line is its position plus the header.
    assert body.decode("cp949").splitlines()[3].startswith("합성 셋째 행,")


@pytest.mark.parametrize(
    ("row", "reason"),
    [
        (("합성", "분전반 구매", "합성 시험기관", "2999.01.01", "2000.01.07"), "found 5"),
        (("합성 분전반", "합성 시험기관", "2999.01.01"), "found 3"),
        ((), "found 0"),
        (kr_row(title=""), "제목 is empty"),
        (kr_row(buyer=" "), "기관명 is empty"),
        (kr_row(closes="2999.1.31"), "입찰종료일 is not a recognised date"),
        (kr_row(closes="2999.01-31"), "입찰종료일 is not a recognised date"),
        (kr_row(closes="2999.01.31 18:00"), "입찰종료일 is not a recognised date"),
        (kr_row(closes="2999.02.30"), "입찰종료일 is not a real date"),
        (kr_row(posted="추후 공지"), "등록일 is not a recognised date"),
    ],
)
def test_invalid_rows_are_reported_not_dropped(row: tuple[str, ...], reason: str) -> None:
    result = parse(bid_csv([kr_row(), row]))

    assert len(result.notices) == 1
    (error,) = result.errors
    assert error.position == 2
    assert reason in error.reason


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        (b"", "expected columns"),
        (b"<html><body>Synthetic maintenance page</body></html>", "expected columns"),
        (
            bid_csv([kr_row()], header=("제목", "기관명", "등록일", "입찰종료일")),
            "expected columns",
        ),
        (bid_csv([kr_row()], header=(*KR_COLUMNS, "링크")), "expected columns"),
        (bid_csv([]), "no tender rows"),
        (bid_csv([kr_row(title=""), kr_row(buyer="")]), "all 2 rows are invalid"),
        (bid_csv([kr_row()]) + b"\xff\xff", "not valid cp949"),
        (bid_csv([kr_row(title="a" * 200_000)]), "cannot be read as CSV"),
    ],
    ids=[
        "empty",
        "error page",
        "columns reordered",
        "column added",
        "header only",
        "all invalid",
        "wrong encoding",
        "oversized field",
    ],
)
def test_untrustworthy_file_fails_loudly(body: bytes, reason: str) -> None:
    with pytest.raises(FeedError, match=reason):
        parse(body)


def test_the_source_posts_the_csv_button_request_after_its_checks() -> None:
    site = FakeSite({CSV_URL: (200, bid_csv([kr_row()]))})
    source = KrAlio()

    result = source.read(source.download(site))

    assert site.requested == [
        "https://www.alio.go.kr/robots.txt",
        "https://www.alio.go.kr/.well-known/tdmrep.json",
        CSV_URL,
    ]
    ((url, post),) = site.posted
    assert url == CSV_URL
    assert post.content_type == "application/json;charset=utf-8"
    assert json.loads(post.body) == {"type": "title", "word": "", "pageNo": 1, "area": ""}
    assert len(result.notices) == 1


def test_every_registered_source_has_its_own_id_and_a_recorded_access_check() -> None:
    record = (Path(__file__).parents[1] / "docs" / "sources.md").read_text(encoding="utf-8")
    ids = [source.info.id for source in SOURCES]

    assert len(set(ids)) == len(ids)
    for source in SOURCES:
        document, entry = source.info.evidence.split(", ")
        assert document == "docs/sources.md"
        assert f"\n### {entry}: " in record
