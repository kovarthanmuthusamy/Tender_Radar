"""A fake ALIO answers here. No request leaves the machine. All tenders are SYNTHETIC."""

import datetime as dt
import json
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest

from tender_radar.collect.documents import (
    Access,
    Why,
    find_documents,
    load_sites,
    search_word,
)
from tender_radar.collect.transport import Post, Response
from tender_radar.core.notice import Link, LinkKind, Notice, SourceDate, SourceText

SITES = load_sites(Path(__file__).parents[1] / "config" / "document_sites.toml")
TITLE = "[T00000001]합성 분전반_옥내_노출형 등 4면 (시험SS)"
ALIO_TITLE = "[T00000001]합성 분전반,옥내,노출형 등 4면 (시험SS)"
BUYER = "한국전력공사"


def notice(title: str = TITLE, source: str = "kr-alio", closes: str = "2999.01.02") -> Notice:
    return Notice(
        source_id=source,
        positions=(1,),
        title=(SourceText("제목", "ko", title),),
        buyer=(SourceText("기관명", "ko", BUYER),),
        link=Link(
            "https://www.alio.go.kr/occasional/bidList.do"
            if source == "kr-alio"
            else "https://pcms2.gld.gov.hk/iprod/x",
            LinkKind.LIST,
        ),
        closes=SourceDate("입찰종료일", closes, dt.date(2999, 1, 2), None),
    )


def row(title: str = ALIO_TITLE, seq: int = 7, end: str = "29990102", buyer: str = BUYER) -> Any:
    return {"rtitle": title, "pname": buyer, "bidInfoEndDt": end, "seq": seq}


def detail(title: str = ALIO_TITLE, refr: str | None = None, files: Any = None) -> Any:
    files = (
        files
        if files is not None
        else [
            {
                "fileNm": "규격서.pdf",
                "fileNo": "https://srm.kepco.net/printDownloadAttachment.do?id=x",
            }
        ]
    )
    return {"bidDtl": {"rtitle": title, "refrUrl": refr}, "fileList": files}


class FakeAlio:
    def __init__(
        self,
        results: list[Any] | None = None,
        detail_data: Any = None,
        robots: bytes = b"User-agent: *\nAllow: /\n",
        status: int = 200,
    ) -> None:
        self.results = results if results is not None else [row()]
        self.detail_data = detail_data if detail_data is not None else detail()
        self.robots = robots
        self.status = status
        self.urls: list[str] = []

    def __call__(self, url: str, post: Post | None = None) -> Response:
        self.urls.append(url)
        path = urlsplit(url).path
        if path == "/robots.txt":
            return Response(url, 200, {}, self.robots)
        if path.endswith("tdmrep.json"):
            return Response(url, 404, {}, b"")
        if path.endswith("findBidList.json"):
            data: Any = {"result": self.results}
        elif path.endswith("findBidDtl.json"):
            data = self.detail_data
        else:
            return Response(url, 404, {}, b"")
        body = json.dumps({"status": "success", "data": data}, ensure_ascii=False).encode()
        return Response(url, self.status, {}, body)


def run(notices: list[Notice], fake: FakeAlio, **kwargs: Any) -> Any:
    pauses: list[float] = []
    return find_documents(notices, SITES, fake, pauses.append, **kwargs), pauses


def test_a_matched_tender_gets_its_notice_documents_and_page_but_titles_only() -> None:
    fake = FakeAlio()
    (status,), _ = run([notice()], fake)
    assert status.access is Access.TITLES_ONLY
    assert status.why is Why.PORTAL_NOT_CLEARED
    assert status.portal == "srm.kepco.net"
    assert "not reached" in status.detail
    assert status.source_page == "https://www.alio.go.kr/occasional/bidDtl.do?seq=7"
    assert [d.name for d in status.documents] == ["규격서.pdf"]
    searched = parse_qs(urlsplit(fake.urls[2]).query)["word"]
    assert searched == ["T00000001"]


def test_requests_are_paced_and_the_access_files_come_first() -> None:
    fake = FakeAlio()
    _, pauses = run([notice(), notice()], fake)
    assert urlsplit(fake.urls[0]).path == "/robots.txt"
    assert urlsplit(fake.urls[1]).path == "/.well-known/tdmrep.json"
    assert len(fake.urls) == 2 + 4
    assert pauses == [1.0] * 4


def test_a_portal_without_a_scheme_is_read() -> None:
    fake = FakeAlio(detail_data=detail(refr="ebid.lh.or.kr/notice?id=1", files=[]))
    (status,), _ = run([notice()], fake)
    assert status.portal == "ebid.lh.or.kr"
    assert "terms not found" in status.detail


def test_an_unlisted_portal_is_not_checked() -> None:
    fake = FakeAlio(detail_data=detail(refr="https://other.example.invalid/n", files=[]))
    (status,), _ = run([notice()], fake)
    assert status.why is Why.PORTAL_NOT_CLEARED
    assert "not checked" in status.detail


def test_no_link_and_no_files_is_reported() -> None:
    fake = FakeAlio(detail_data=detail(files=[]))
    (status,), _ = run([notice()], fake)
    assert status.why is Why.NO_DOCUMENTS_LISTED


@pytest.mark.parametrize(
    "results",
    [
        [],
        [row(buyer="다른 기관")],
        [row(end="29990103")],
        [row(title="[T00000001]다른 제목")],
        [row(), row(seq=8)],
    ],
)
def test_no_or_ambiguous_match_is_a_failed_lookup_never_a_guess(results: list[Any]) -> None:
    fake = FakeAlio(results=results)
    (status,), _ = run([notice()], fake)
    assert status.why is Why.LOOKUP_FAILED
    assert status.source_page is None
    assert not any("findBidDtl" in url for url in fake.urls)


def test_a_detail_record_for_another_tender_is_refused() -> None:
    fake = FakeAlio(detail_data=detail(title="[T00000001]다른 공고"))
    (status,), _ = run([notice()], fake)
    assert status.why is Why.LOOKUP_FAILED


def test_an_error_status_fails_only_that_lookup() -> None:
    fake = FakeAlio(status=500)
    statuses, _ = run([notice(), notice()], fake)
    assert [s.why for s in statuses] == [Why.LOOKUP_FAILED, Why.LOOKUP_FAILED]


def test_a_robots_block_stops_every_alio_lookup() -> None:
    fake = FakeAlio(robots=b"User-agent: *\nDisallow: /occasional/\n")
    statuses, _ = run([notice(), notice()], fake)
    assert {s.why for s in statuses} == {Why.SOURCE_ACCESS_REFUSED}
    assert len(fake.urls) == 1


def test_hong_kong_has_no_route_and_sends_nothing() -> None:
    fake = FakeAlio()
    (status,), _ = run([notice(source="hk-gld")], fake)
    assert status.why is Why.NO_ROUTE
    assert "not established" in status.detail
    assert fake.urls == []


def test_every_response_is_kept_with_its_hash(tmp_path: Path) -> None:
    fake = FakeAlio()
    run([notice()], fake, save=tmp_path)
    saved = sorted(tmp_path.iterdir())
    assert len(saved) == 2
    meta = json.loads((saved[0] / "meta.json").read_text())
    assert len(meta["sha256"]) == 64


def test_the_search_word_is_the_reference_number_or_the_longest_word() -> None:
    assert search_word("(재공고)[G012606094]신남원S/S 분전반") == "G012606094"
    assert search_word("창원 제3아파트형공장 노후 배전반 교체 공사") == "창원 제3아파트형공장 노후"
    lh = (
        "(사회적협동조합)울산다운2 공공주택지구 공원등 전기공사 3공구 지급자재(분전반) 제작 및 납품"
    )
    assert search_word(lh) == "울산다운2 공공주택지구 공원등"
    korail = "재공고_총액_적격)KTX차량출입문개폐장치 승강문장치용회전모터 수리키트 1점_수단"
    assert search_word(korail) == "적격)KTX차량출입문개폐장치 승강문장치용회전모터 수리키트"
    for title in (lh, korail):
        assert search_word(title) in title


def test_a_file_alio_keeps_gets_alio_link_and_the_no_attachment_entry_is_skipped() -> None:
    files = [
        {"fileNm": "입찰설명서.pdf", "fileNo": "3090970"},
        {"fileNm": "첨부없음", "fileNo": "file URL"},
    ]
    fake = FakeAlio(detail_data=detail(refr="https://srm.kepco.net/n?id=1", files=files))
    (status,), _ = run([notice()], fake)
    assert [(d.name, d.url) for d in status.documents] == [
        ("입찰설명서.pdf", "https://www.alio.go.kr/download/download.json?fileNo=3090970")
    ]
    assert not any("download.json" in url for url in fake.urls)


def test_alio_itself_is_listed_and_not_cleared() -> None:
    from tender_radar.collect.documents import load_sites

    sites = load_sites(Path(__file__).parents[1] / "config" / "document_sites.toml")
    assert sites["www.alio.go.kr"].cleared is False
