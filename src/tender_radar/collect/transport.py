"""HTTP GET and POST with a generic client name, no cookies and no redirects to another host."""

import http.client
import sys
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from email.message import Message
from typing import IO, Protocol
from urllib.parse import urljoin, urlsplit

from tender_radar.core.errors import FetchError

# Deliberately generic: it carries no personal or project details.
USER_AGENT = "notice-feed-reader/0.1"
TIMEOUT_SECONDS = 30
# The one posted request builds a large file. On 28 November 2026 it took about 37 seconds
# (docs/sources.md, KR-5). This limits each wait, not the whole download.
POST_TIMEOUT_SECONDS = 90
MAX_BYTES = 20_000_000
MAX_REDIRECTS = 3
REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
# A source is read once a day, so one network glitch must not lose it. Only failures that may
# pass are retried: no answer, or a server error. A refusal (4xx) is never retried.
RETRY_WAITS = (10.0, 30.0, 60.0)
RETRY_STATUSES = frozenset({500, 502, 503, 504})


@dataclass(frozen=True)
class Response:
    """One HTTP response: status, headers and body."""

    url: str
    status: int
    headers: Mapping[str, str]
    """Header names are lower case. Repeated headers are joined with a comma."""
    body: bytes


@dataclass(frozen=True)
class Post:
    content_type: str
    body: bytes


class Transport(Protocol):
    def __call__(self, url: str, post: Post | None = None) -> Response:
        """Send one request and never follow a redirect. With `post`, send it as a POST."""
        ...


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Redirects are returned, not followed, so each target can be checked first."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: http.client.HTTPMessage,
        newurl: str,
    ) -> None:
        """Do not follow: the caller checks the target and follows it itself."""
        return None


def _headers(message: Message) -> dict[str, str]:
    """Response headers with lower-case names; repeated headers are joined."""
    joined: dict[str, str] = {}
    for name, value in message.items():
        key = name.lower()
        joined[key] = f"{joined[key]}, {value}" if key in joined else value
    return joined


def _read(url: str, status: int, message: Message, stream: IO[bytes]) -> Response:
    """Read a response body up to the size limit."""
    headers = _headers(message)
    body = stream.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise FetchError(f"{url}: response is larger than {MAX_BYTES} bytes")
    declared = headers.get("content-length", "")
    if declared.isdigit() and len(body) < int(declared):
        raise FetchError(f"{url}: response was cut short ({len(body)} of {declared} bytes)")
    return Response(url=url, status=status, headers=headers, body=body)


def send(url: str, post: Post | None = None) -> Response:
    """Send one request and return the response. Network failures raise FetchError."""
    if urlsplit(url).scheme not in {"http", "https"}:
        raise FetchError(f"{url}: only http and https URLs are allowed")
    # The opener has no cookie handling, so cookies are neither kept nor sent back.
    opener = urllib.request.build_opener(_NoRedirect)
    headers = {"User-Agent": USER_AGENT}
    data = None
    timeout = TIMEOUT_SECONDS
    if post is not None:
        headers["Content-Type"] = post.content_type
        data = post.body
        timeout = POST_TIMEOUT_SECONDS
    request = urllib.request.Request(url, data=data, headers=headers)  # noqa: S310
    try:
        try:
            with opener.open(request, timeout=timeout) as reply:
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


def retrying(
    transport: Transport,
    sleep: Callable[[float], None],
    waits: tuple[float, ...] = RETRY_WAITS,
) -> Transport:
    """The same transport, retrying a request that got no answer or a server error."""

    def call(url: str, post: Post | None = None) -> Response:
        """Send, and retry after a wait if there is no answer or a server error."""
        for attempt, wait in enumerate((*waits, None), start=1):
            try:
                response = transport(url, post)
            except FetchError as error:
                if wait is None:
                    raise
                why = str(error)
            else:
                if wait is None or response.status not in RETRY_STATUSES:
                    return response
                why = f"{url}: HTTP {response.status}"
            print(f"RETRY {attempt}/{len(waits)} in {wait:g} s: {why}", file=sys.stderr)
            sleep(wait)
        raise AssertionError("unreachable")

    return call
