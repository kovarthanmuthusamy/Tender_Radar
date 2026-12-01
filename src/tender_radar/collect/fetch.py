"""Fetch a source's data only after its access checks pass."""

import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urlsplit, urlunsplit

from tender_radar.collect.access import check_headers, check_robots, check_tdmrep
from tender_radar.collect.transport import Post, Transport, get, send
from tender_radar.core.errors import FetchError


@dataclass(frozen=True)
class Snapshot:
    """The exact bytes received, so every later fact can be traced to them."""

    url: str
    fetched_at: datetime
    body: bytes
    sha256: str
    access_checks: tuple[str, ...]
    sent: Post | None = None
    """What was posted to get these bytes. None means a plain GET."""


def fetch_feed(
    url: str,
    transport: Transport = send,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    post: Post | None = None,
) -> Snapshot:
    """Check robots.txt, then tdmrep.json, then fetch with a GET, or with `post` if given.

    Each response is judged before the next request is sent.
    """
    parts = urlsplit(url)

    def on_same_host(path: str) -> str:
        return urlunsplit((parts.scheme, parts.netloc, path, "", ""))

    robots = get(on_same_host("/robots.txt"), transport)
    robots_note = check_robots(robots, url)

    tdmrep_note = check_tdmrep(get(on_same_host("/.well-known/tdmrep.json"), transport))

    def check_redirect(target: str) -> None:
        check_robots(robots, target)

    if post is None:
        response = get(url, transport, before_redirect=check_redirect)
    else:
        # Sent once. Any redirect fails the status check below instead of being followed.
        response = transport(url, post)
    if response.status != 200:
        raise FetchError(f"{url}: HTTP {response.status}")
    header_note = check_headers(response.headers)
    return Snapshot(
        url=url,
        fetched_at=clock(),
        body=response.body,
        sha256=hashlib.sha256(response.body).hexdigest(),
        access_checks=(robots_note, tdmrep_note, header_note),
        sent=post,
    )
