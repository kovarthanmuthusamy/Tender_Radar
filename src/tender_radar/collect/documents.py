"""Whether each tender's own documents can be reached, and where they are.

For South Korea the list file has no link to a notice. ALIO's search and detail requests,
which its own pages use, give the buyer's notice address and document names. They are not
documented by ALIO; the project lead allowed them on 2026-11-29 for selected tenders only
(docs/sources.md, KR-5). A buyer portal is used only if config/document_sites.toml says it is
cleared. None is cleared yet, so no buyer document is downloaded in this version.

A lookup that fails or is ambiguous is reported, never guessed.
"""

import hashlib
import json
import re
import time
import tomllib
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit

from tender_radar.collect.access import check_headers, check_robots, check_tdmrep
from tender_radar.collect.transport import Response, Transport, get, send
from tender_radar.core.errors import ProfileError, SourceError
from tender_radar.core.notice import Notice

ALIO = "https://www.alio.go.kr"
SEARCH = ALIO + "/occasional/findBidList.json?type=title&word={word}&pageNo=1&area="
DETAIL = ALIO + "/occasional/findBidDtl.json?seq={seq}"
PAGE = ALIO + "/occasional/bidDtl.do?seq={seq}"
# A file ALIO keeps itself has a bare number; ALIO's page links it here. Built, never requested.
ALIO_FILE = ALIO + "/download/download.json?fileNo={number}"
# ALIO's placeholder entry when a notice has no attachment.
NO_ATTACHMENT = "첨부없음"
PAUSE_SECONDS = 1.0
REFERENCE = re.compile(r"\[([A-Za-z0-9]{8,})\]")


class Access(StrEnum):
    FULL_DOCUMENTS = "full documents"
    TITLES_ONLY = "titles only"


class Why(StrEnum):
    """Why a tender has titles only. Counted in the report."""

    PORTAL_NOT_CLEARED = "buyer portal not cleared"
    PORTAL_CLEARED_NO_DOWNLOAD = "buyer portal cleared, but download is not built yet"
    NO_DOCUMENTS_LISTED = "no notice link or documents listed"
    LOOKUP_FAILED = "document lookup failed"
    SOURCE_ACCESS_REFUSED = "the source's access check failed"
    NO_ROUTE = "no cleared route to this source's documents"


@dataclass(frozen=True)
class Site:
    host: str
    status: str
    cleared: bool
    evidence: str


def load_sites(path: Path) -> dict[str, Site]:
    """Read config/document_sites.toml: the buyer portals and whether each is cleared."""
    try:
        document = tomllib.loads(path.read_text(encoding="utf-8"))
        sites = [
            Site(str(s["host"]).lower(), str(s["status"]), bool(s["cleared"]), str(s["evidence"]))
            for s in document["site"]
        ]
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise ProfileError(f"{path}: cannot read the document sites ({error})") from error
    except (KeyError, TypeError) as error:
        raise ProfileError(f"{path}: missing or invalid site entry ({error!r})") from error
    return {site.host: site for site in sites}


@dataclass(frozen=True)
class Document:
    name: str
    url: str


def _document(item: dict[str, Any]) -> Document | None:
    """One `fileList` entry: a link to the buyer's portal, or the number of a file on ALIO."""
    name = str(item.get("fileNm", "")).strip()
    number = str(item.get("fileNo", "")).strip()
    if not number or name == NO_ATTACHMENT:
        return None
    if number.isdigit():
        return Document(name, ALIO_FILE.format(number=number))
    return Document(name, number)


@dataclass(frozen=True)
class DocumentStatus:
    """What is known about one tender's documents, and why they were or were not read."""

    notice: Notice
    access: Access
    why: Why | None
    detail: str
    portal: str | None
    """The buyer portal's host, if known."""
    notice_url: str | None
    """The buyer's own notice address, as ALIO gives it. Not opened."""
    source_page: str | None
    """A page for this one tender on the source site, if known."""
    documents: tuple[Document, ...] = ()
    """Names and addresses as listed. Not opened."""


def _plain(value: str) -> str:
    """For matching only: ALIO's titles have commas where the list file has underscores."""
    text = unicodedata.normalize("NFKC", value).casefold()
    return re.sub(r"[\s_,]", "", text)


def _digits(value: str) -> str:
    return re.sub(r"\D", "", value)


def search_word(title: str) -> str:
    """The reference number if the title has one. Otherwise the first three words of the
    longest part of the title outside brackets and underscores: ALIO's copy may have commas
    where the list file has underscores, and the search matches a run of the title."""
    found = REFERENCE.search(title)
    if found:
        return found[1]
    pieces = re.split(r"_|\([^)]*\)|\[[^\]]*\]", title)
    words = max(pieces, key=lambda piece: len(piece.strip())).split()
    return " ".join(words[:3]) or title.strip()


def _host(url: str) -> str | None:
    target = url if "//" in url else "//" + url
    return urlsplit(target).hostname


class _Alio:
    """ALIO's search and detail requests, paced and saved with their hashes."""

    def __init__(
        self,
        transport: Transport,
        sleep: Callable[[float], None],
        save: Path | None,
    ) -> None:
        self.transport = transport
        self.sleep = sleep
        self.save = save
        self.sent = 0

    def json(self, url: str) -> Any:
        """One ALIO request, after the pause; returns the reply's data or raises SourceError."""
        if self.sent:
            self.sleep(PAUSE_SECONDS)
        self.sent += 1
        response = self.transport(url)
        self._keep(response)
        if response.status != 200:
            raise SourceError(f"HTTP {response.status} from {url}")
        check_headers(response.headers)
        try:
            body = json.loads(response.body.decode("utf-8"))
        except ValueError as error:
            raise SourceError(f"not JSON: {url}") from error
        if not isinstance(body, dict) or body.get("status") != "success":
            raise SourceError(f"ALIO did not report success: {url}")
        return body.get("data")

    def _keep(self, response: Response) -> None:
        """Save one ALIO response and its SHA-256 in the run's documents folder."""
        if self.save is None:
            return
        folder = self.save / f"{self.sent:04d}"
        folder.mkdir(parents=True)
        (folder / "body").write_bytes(response.body)
        meta = {
            "url": response.url,
            "status": response.status,
            "fetched_at": datetime.now(UTC).isoformat(),
            "sha256": hashlib.sha256(response.body).hexdigest(),
            "headers": dict(response.headers),
        }
        (folder / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2))


def _match(rows: list[dict[str, Any]], notice: Notice) -> dict[str, Any]:
    """The one search result with the same title, buyer and closing date, or an error."""
    title, buyer = _plain(notice.title[0].value), notice.buyer[0].value.strip()
    closes = _digits(notice.closes.value) if notice.closes else ""
    found = [
        row
        for row in rows
        if _plain(str(row.get("rtitle", ""))) == title
        and str(row.get("pname", "")).strip() == buyer
        and _digits(str(row.get("bidInfoEndDt") or "")) == closes
    ]
    if len(found) != 1:
        raise SourceError(f"{len(found)} matching results in ALIO's first page of search results")
    return found[0]


def _korea(notice: Notice, alio: _Alio, sites: dict[str, Site]) -> DocumentStatus:
    """Find one Korean tender's detail record on ALIO and list its documents."""

    def titles_only(why: Why, detail: str, **known: Any) -> DocumentStatus:
        values = {"portal": None, "notice_url": None, "source_page": None, **known}
        return DocumentStatus(notice, Access.TITLES_ONLY, why, detail, **values)

    try:
        word = search_word(notice.title[0].value)
        data = alio.json(SEARCH.format(word=quote(word)))
        rows = data.get("result") if isinstance(data, dict) else None
        if not isinstance(rows, list):
            raise SourceError("no result list in ALIO's search reply")
        seq = _match(rows, notice)["seq"]
        data = alio.json(DETAIL.format(seq=quote(str(seq))))
        detail = data.get("bidDtl") if isinstance(data, dict) else None
        if not isinstance(detail, dict) or _plain(str(detail.get("rtitle", ""))) != _plain(
            notice.title[0].value
        ):
            raise SourceError("ALIO's detail record does not match the tender")
    except SourceError as error:
        return titles_only(Why.LOOKUP_FAILED, str(error))

    page = PAGE.format(seq=quote(str(seq)))
    notice_url = str(detail.get("refrUrl") or "").strip() or None
    files = data.get("fileList") if isinstance(data, dict) else None
    documents = tuple(
        document
        for item in (files if isinstance(files, list) else [])
        if isinstance(item, dict) and (document := _document(item))
    )
    hosts = [h for h in [_host(notice_url or "")] + [_host(d.url) for d in documents] if h]
    portal = hosts[0].lower() if hosts else None
    known = {
        "portal": portal,
        "notice_url": notice_url,
        "source_page": page,
        "documents": documents,
    }
    if portal is None:
        return titles_only(Why.NO_DOCUMENTS_LISTED, "ALIO lists no notice link or file", **known)
    site = sites.get(portal)
    if site is None:
        return titles_only(Why.PORTAL_NOT_CLEARED, f"{portal}: not checked", **known)
    if not site.cleared:
        return titles_only(Why.PORTAL_NOT_CLEARED, f"{portal}: {site.status}", **known)
    return titles_only(Why.PORTAL_CLEARED_NO_DOWNLOAD, f"{portal}: {site.status}", **known)


def find_documents(
    notices: Sequence[Notice],
    sites: dict[str, Site],
    transport: Transport = send,
    sleep: Callable[[float], None] = time.sleep,
    save: Path | None = None,
) -> tuple[DocumentStatus, ...]:
    """One status per notice, in order. `save` keeps every ALIO response with its hash."""
    alio = _Alio(transport, sleep, save)
    refused: str | None = None
    if any(n.source_id == "kr-alio" for n in notices):
        try:
            robots = get(ALIO + "/robots.txt", transport)
            check_robots(robots, SEARCH.format(word="x"))
            check_robots(robots, DETAIL.format(seq="1"))
            check_tdmrep(get(ALIO + "/.well-known/tdmrep.json", transport))
            alio.sent = 2
        except SourceError as error:
            refused = str(error)

    results = []
    for notice in notices:
        if notice.source_id == "kr-alio":
            if refused is None:
                results.append(_korea(notice, alio, sites))
            else:
                results.append(
                    DocumentStatus(
                        notice,
                        Access.TITLES_ONLY,
                        Why.SOURCE_ACCESS_REFUSED,
                        refused,
                        None,
                        None,
                        None,
                    )
                )
            continue
        host = _host(notice.link.url)
        site = sites.get(host.lower()) if host else None
        detail = f"{host}: {site.status}" if site else "no document route has been checked"
        results.append(
            DocumentStatus(
                notice,
                Access.TITLES_ONLY,
                Why.NO_ROUTE,
                detail,
                host,
                notice.link.url,
                notice.link.url,
            )
        )
    return tuple(results)
