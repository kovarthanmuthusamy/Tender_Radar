"""Small helpers that show tender text safely in Markdown, and give each tender its ID."""

import hashlib
import re
import unicodedata
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

from tender_radar.core.notice import Notice

NOT_IN_SOURCE = "not in source"


def cell(value: str) -> str:
    """A value for a Markdown table cell: a | would end the cell, so it is escaped."""
    return value.replace("|", "\\|")


def code(text: str) -> str:
    """Tender text as an inline code span: no Markdown inside it is read."""
    clean = " ".join(str(text).split()).replace("`", "'")
    return f"`{clean}`" if clean else "`(empty)`"


def link(url: str | None) -> str:
    """A clickable link only for a well-formed http(s) address; otherwise plain text.

    ALIO gives some buyer addresses without a scheme; those get https only if they start
    with a host name, so text such as "javascript:..." never becomes a link.
    """
    if not url:
        return "none"
    if set(url) & set(" <>`\n\"'"):
        return code(url)
    full = url
    if "://" not in url:
        if not re.match(r"^[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+(/|$)", url):
            return code(url)
        full = "https://" + url
    parts = urlsplit(full)
    if parts.scheme in ("http", "https") and parts.hostname and "." in parts.hostname:
        return f"<{full}>"
    return code(url)


def trace(notice: Notice, sources: Mapping[str, Mapping[str, Any]]) -> str:
    """Where a tender came from: the record number, the saved file and its hash."""
    source = sources.get(notice.source_id, {})
    places = ", ".join(str(p) for p in notice.positions)
    return (
        f"{notice.source_id} record {places} in `{source.get('saved_file', '?')}` "
        f"(SHA-256 {str(source.get('sha256', '?'))[:16]}…)"
    )


def tender_id(notice: Notice) -> str:
    """The same from day to day while the tender's title, buyer and closing date stay the same.
    Row numbers move between days, and reference codes repeat across lots, so neither is used.
    """
    parts = [notice.title[0].value, notice.buyer[0].value if notice.buyer else ""]
    parts.append(notice.closes.value if notice.closes else "")
    text = "\n".join(unicodedata.normalize("NFKC", part).strip() for part in parts)
    return f"{notice.source_id}-{hashlib.sha256(text.encode()).hexdigest()[:10]}"
