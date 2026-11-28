from dataclasses import asdict
from datetime import datetime

import pytest

from synthetic import FAKE_EMAIL, FAKE_PHONE, feed, record
from tender_radar.errors import FeedError
from tender_radar.hk_gld import FEED_URL, parse
from tender_radar.records import HKT, Status


def test_copies_source_facts() -> None:
    source = record(SubjectEnglish="  Spacing  inside is kept  ")
    (tender,) = parse(feed([source])).tenders

    assert tender.source_id == "hk-gld"
    assert tender.tender_no == "TEST/001"
    assert tender.subject_en == "Spacing  inside is kept"
    assert tender.subject_zh == source["SubjectChinese"]
    assert tender.quantity_en == source["ETQtyDescriptionEnglish"]
    assert tender.application_zh == source["ETApplicationChinese"]
    assert tender.delivery_en == source["DeliveryScheduleEnglish"]
    assert tender.status is Status.ISSUED
    assert tender.publisher_link == source["Link"]


def test_buyer_is_the_requisitioning_department() -> None:
    (tender,) = parse(feed([record()])).tenders

    assert tender.buyer_en == "Synthetic Requisitioning Department"
    assert tender.issuer_en == "Synthetic Issuing Department"


def test_times_are_hong_kong_times() -> None:
    result = parse(feed([record()]))

    assert result.tenders[0].issued_at == datetime(2000, 1, 7, 9, tzinfo=HKT)
    assert result.tenders[0].closes_at == datetime(2999, 1, 1, 12, tzinfo=HKT)
    assert result.generated_at == datetime(2000, 1, 7, 13, tzinfo=HKT)


def test_position_is_the_place_in_the_feed_counting_rejected_records() -> None:
    source = [
        record(TenderNo="TEST/001"),
        record(TenderNo="TEST/002", Status="X"),
        record(TenderNo="TEST/003"),
    ]

    result = parse(feed(source))

    assert [(t.position, t.tender_no) for t in result.tenders] == [
        (1, "TEST/001"),
        (3, "TEST/003"),
    ]
    assert [t.feed_link for t in result.tenders] == [
        f"{FEED_URL}#record-1",
        f"{FEED_URL}#record-3",
    ]
    assert result.errors[0].position == 2


def test_contact_details_are_not_recorded() -> None:
    (tender,) = parse(feed([record()])).tenders
    values = " ".join(str(value) for value in asdict(tender).values())

    assert FAKE_EMAIL not in values
    assert FAKE_PHONE not in values


def test_one_language_is_enough() -> None:
    source = record(SubjectEnglish="", ReqDepartmentNameEnglish="")

    (tender,) = parse(feed([source])).tenders

    assert (tender.subject_en, tender.buyer_en) == ("", "")
    assert tender.subject_zh
    assert tender.buyer_zh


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

    assert len(result.tenders) == 1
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


@pytest.mark.parametrize(
    ("value", "expected"), [("Y", True), ("N", False), ("", None), ("yes", None)]
)
def test_change_flags_are_never_guessed(value: str, expected: bool | None) -> None:
    source = record(RevClosingDateIndicator=value, NewAddendumIndicator=value)

    (tender,) = parse(feed([source])).tenders

    assert tender.closing_date_revised is expected
    assert tender.new_addendum is expected


def test_each_change_flag_reads_its_own_field() -> None:
    source = record(RevClosingDateIndicator="Y", NewAddendumIndicator="N")

    (tender,) = parse(feed([source])).tenders

    assert (tender.closing_date_revised, tender.new_addendum) == (True, False)


def test_missing_generation_date_is_not_invented() -> None:
    assert parse(feed([record()], generated="")).generated_at is None
