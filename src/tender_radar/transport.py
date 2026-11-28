"""HTTP GET with a generic client name and no redirects to another host."""

import http.client
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from email.message import Message
from typing import IO
from urllib.parse import urljoin, urlsplit

from tender_radar.errors import FetchError

# Deliberately generic: it carries no personal or project details.
USER_AGENT = "notice-feed-reader/0.1"
TIMEOUT_SECONDS = 30
MAX_BYTES = 20_000_000
MAX_REDIRECTS = 3
REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})


@dataclass(frozen=True)
class Response:
    url: str
    status: int
    headers: Mapping[str, str]
    """Header names are lower case. Repeated headers are joined with a comma."""
    body: bytes


Transport = Callable[[str], Response]
"""Sends one request and never follows a redirect."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: http.client.HTTPMessage,
        newurl: str,
    ) -> None:
        return None


def _headers(message: Message) -> dict[str, str]:
    joined: dict[str, str] = {}
    for name, value in message.items():
        key = name.lower()
        joined[key] = f"{joined[key]}, {value}" if key in joined else value
    return joined


def _read(url: str, status: int, message: Message, stream: IO[bytes]) -> Response:
    headers = _headers(message)
    body = stream.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise FetchError(f"{url}: response is larger than {MAX_BYTES} bytes")
    declared = headers.get("content-length", "")
    if declared.isdigit() and len(body) < int(declared):
        raise FetchError(f"{url}: response was cut short ({len(body)} of {declared} bytes)")
    return Response(url=url, status=status, headers=headers, body=body)


def send(url: str) -> Response:
    if urlsplit(url).scheme not in {"http", "https"}:
        raise FetchError(f"{url}: only http and https URLs are allowed")
    opener = urllib.request.build_opener(_NoRedirect)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})  # noqa: S310
    try:
        try:
            with opener.open(request, timeout=TIMEOUT_SECONDS) as reply:
                return _read(url, reply.status, reply.headers, reply)
        except urllib.error.HTTPError as error:
            # 3xx, 4xx and 5xx are answers the caller has to judge.
            with error:
                return _read(url, error.code, error.headers, error)
    except (OSError, http.client.HTTPException) as error:
        raise FetchError(f"{url}: request failed ({error})") from error


def get(
    url: str,
    transport: Transport = send,
    before_redirect: Callable[[str], None] | None = None,
) -> Response:
    """Fetch a URL, following redirects only within the same scheme and host.

    `before_redirect` is called with each new URL so the caller can check it first.
    """
    origin = urlsplit(url)[:2]
    for _ in range(MAX_REDIRECTS + 1):
        response = transport(url)
        if response.status not in REDIRECT_STATUSES:
            return response
        location = response.headers.get("location")
        if not location:
            raise FetchError(f"{url}: redirect without a location")
        target = urljoin(url, location)
        if urlsplit(target)[:2] != origin:
            raise FetchError(f"{url}: refused a redirect to another host or scheme ({target})")
        if before_redirect:
            before_redirect(target)
        url = target
    raise FetchError(f"{url}: too many redirects")
