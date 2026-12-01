import datetime as dt
from dataclasses import asdict

import pytest

from synthetic import FAKE_EMAIL, FAKE_PHONE, FakeSite, feed, record
from tender_radar.collect.sources.hk_gld import FEED_URL, HKT, HkGld, parse
from tender_radar.core.errors import FeedError
from tender_radar.core.notice import LinkKind, Notice, SourceDate, SourceText, Status


def only(**overrides: str) -> Notice:
    (notice,) = parse(feed([record(**overrides)])).notices
    return notice


def values(texts: tuple[SourceText, ...]) -> dict[str, str]:
    return {text.field: text.value for text in texts}


def test_copies_source_facts_with_their_field_names() -> None:
    source = record(SubjectEnglish="  Spacing  inside is kept  ")

    notice = only(SubjectEnglish=source["SubjectEnglish"])

    assert notice.source_id == "hk-gld"
    assert notice.title == (
        SourceText("SubjectEnglish", "en", "Spacing  inside is kept"),
        SourceText("SubjectChinese", "zh-Hant", source["SubjectChinese"]),
    )
    assert notice.reference == SourceText("TenderNo", None, "TEST/001")
    assert notice.status is Status.ISSUED
    assert (notice.link.url, notice.link.kind) == (source["Link"], LinkKind.NOTICE)


def test_quantity_and_application_are_the_searchable_description() -> None:
    assert values(only().description) == {
        name: record()[name]
        for name in (
            "ETQtyDescriptionEnglish",
            "ETQtyDescriptionChinese",
            "ETApplicationEnglish",
            "ETApplicationChinese",
        )
    }


def test_buyer_is_the_requisitioning_department_and_the_issuer_is_a_detail() -> None:
    notice = only()

    assert notice.buyer[0].value == "Synthetic Requisitioning Department"
    assert values(notice.details)["IssuingDepartmentNameEnglish"] == "Synthetic Issuing Department"
    assert values(notice.details)["DeliveryScheduleEnglish"] == record()["DeliveryScheduleEnglish"]


def test_dates_keep_the_source_text_and_are_hong_kong_local() -> None:
    result = parse(feed([record()]))
    (notice,) = result.notices

    assert notice.posted == SourceDate(
        "IssueDateTime", "2000-01-07 09:00:00", dt.date(2000, 1, 7), dt.time(9)
    )
    assert notice.closes == SourceDate(
        "ClosingDateTime", "2999-01-01 12:00:00", dt.date(2999, 1, 1), dt.time(12)
    )
    assert result.generated_at == dt.datetime(2000, 1, 7, 13, tzinfo=HKT)


def test_position_is_the_place_in_the_feed_counting_rejected_records() -> None:
    source = [
        record(TenderNo="TEST/001"),
        record(TenderNo="TEST/002", Status="X"),
        record(TenderNo="TEST/003"),
    ]

    result = parse(feed(source))

    assert [
        (item.positions, item.reference.value) for item in result.notices if item.reference
    ] == [((1,), "TEST/001"), ((3,), "TEST/003")]
    assert (result.errors[0].position, result.errors[0].reference) == (2, "TEST/002")


def test_contact_details_are_not_recorded() -> None:
    recorded = str(asdict(only()))

    assert FAKE_EMAIL not in recorded
    assert FAKE_PHONE not in recorded


def test_one_language_is_enough() -> None:
    notice = only(SubjectEnglish="", ReqDepartmentNameEnglish="")

    assert [text.language for text in notice.title] == ["zh-Hant"]
    assert [text.language for text in notice.buyer] == ["zh-Hant"]


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        ({"TenderNo": ""}, "TenderNo is missing"),
        ({"SubjectEnglish": "", "SubjectChinese": ""}, "Subject is empty"),
        (
            {"ReqDepartmentNameEnglish": "", "ReqDepartmentNameChinese": ""},
            "ReqDepartmentName is empty",
        ),
        ({"IssueDateTime": "7 Jan 2000"}, "IssueDateTime is not"),
        ({"ClosingDateTime": "2999-02-30 12:00:00"}, "not a real date"),
        ({"ClosingDateTime": ""}, "ClosingDateTime is missing"),
        ({"Status": "X"}, "unknown Status"),
        ({"Link": "javascript:alert(1)"}, "not an https URL"),
    ],
)
def test_invalid_records_are_reported_not_dropped(overrides: dict[str, str], reason: str) -> None:
    result = parse(feed([record(), record(**overrides)]))

    assert len(result.notices) == 1
    (error,) = result.errors
    assert error.position == 2
    assert reason in error.reason


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        (b"", "not well-formed"),
        (b"<html><body>Request Rejected</body></html>", "unexpected root"),
        (feed([record()])[:-20], "not well-formed"),
        (feed([]), "no tender records"),
        (feed([record(Status="X")]), "all 1 records are invalid"),
        (b'<!DOCTYPE x [<!ENTITY a "b">]><TenderNoticeList/>', "DOCTYPE"),
    ],
)
def test_untrustworthy_feed_fails_loudly(body: bytes, reason: str) -> None:
    with pytest.raises(FeedError, match=reason):
        parse(body)


@pytest.mark.parametrize("value", ["Y", "N", "yes"])
def test_change_flags_are_copied_as_written(value: str) -> None:
    notice = only(RevClosingDateIndicator=value, NewAddendumIndicator="N")

    assert values(notice.details)["RevClosingDateIndicator"] == value
    assert values(notice.details)["NewAddendumIndicator"] == "N"


def test_a_missing_change_flag_is_not_invented() -> None:
    notice = only(RevClosingDateIndicator="", NewAddendumIndicator="")

    assert not {"RevClosingDateIndicator", "NewAddendumIndicator"} & set(values(notice.details))


def test_missing_generation_date_is_not_invented() -> None:
    assert parse(feed([record()], generated="")).generated_at is None


def test_the_source_downloads_after_its_checks_and_reads_what_it_downloaded() -> None:
    site = FakeSite({FEED_URL: (200, feed([record()]))})
    source = HkGld()

    result = source.read(source.download(site))

    assert [url.rsplit("/", 1)[1] for url in site.requested] == [
        "robots.txt",
        "tdmrep.json",
        "TenderNotice.xml",
    ]
    assert len(result.notices) == 1
