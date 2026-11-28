"""SYNTHETIC TEST DATA. None of these tenders, departments or contacts is real."""

from collections.abc import Iterable, Mapping
from xml.sax.saxutils import escape

from tender_radar.transport import Response

FAKE_PHONE = "0000 0000"
FAKE_EMAIL = "synthetic-contact@example.invalid"

DEFAULTS = {
    "TenderNo": "TEST/001",
    "IssueDateTime": "2000-01-07 09:00:00",
    "ClosingDateTime": "2999-01-01 12:00:00",
    "SubjectEnglish": "Synthetic supply of test items",
    "SubjectChinese": "測試項目",
    "ETQtyDescriptionEnglish": "10 test units",
    "ETQtyDescriptionChinese": "十個測試單位",
    "ETApplicationEnglish": "Synthetic application text",
    "ETApplicationChinese": "測試申請",
    "DeliveryScheduleEnglish": "Synthetic delivery text",
    "DeliveryScheduleChinese": "測試交付",
    "ReqDepartmentNameEnglish": "Synthetic Requisitioning Department",
    "ReqDepartmentNameChinese": "測試索購部門",
    "IssuingDepartmentNameEnglish": "Synthetic Issuing Department",
    "IssuingDepartmentNameChinese": "測試招標部門",
    "TelephoneNumber": FAKE_PHONE,
    "Fax": FAKE_PHONE,
    "Email": FAKE_EMAIL,
    "Status": "I",
    "RevClosingDateIndicator": "N",
    "NewAddendumIndicator": "N",
    "Link": "https://example.invalid/tender/TEST-001",
}


def record(**overrides: str) -> dict[str, str]:
    return DEFAULTS | overrides


def feed(records: Iterable[Mapping[str, str]], generated: str = "2000-01-07 13:00:00") -> bytes:
    body = "".join(
        "<TenderNoticeRecord>"
        + "".join(f"<{tag}>{escape(value)}</{tag}>" for tag, value in item.items())
        + "</TenderNoticeRecord>"
        for item in records
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?><!-- SYNTHETIC TEST DATA -->'
        f"<TenderNoticeList><GenerationDate>{generated}</GenerationDate>{body}</TenderNoticeList>"
    ).encode()


class FakeSite:
    """Answers requests from a table and remembers what was asked, in order."""

    def __init__(self, answers: Mapping[str, tuple[int, bytes] | Response]) -> None:
        self.answers = dict(answers)
        self.requested: list[str] = []

    def __call__(self, url: str) -> Response:
        self.requested.append(url)
        answer = self.answers.get(url, (404, b""))
        if isinstance(answer, Response):
            return answer
        status, body = answer
        return Response(url=url, status=status, headers={}, body=body)
