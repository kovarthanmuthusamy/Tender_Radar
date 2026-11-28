import hashlib
import threading
from collections.abc import Iterator
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from synthetic import FakeSite
from tender_radar.errors import AccessRefusedError, FetchError
from tender_radar.fetch import fetch_feed
from tender_radar.transport import Response, send

ROOT = "https://example.invalid"
ROBOTS = f"{ROOT}/robots.txt"
TDMREP = f"{ROOT}/.well-known/tdmrep.json"
FEED = f"{ROOT}/data/feed.xml"


def redirect(url: str, location: str) -> Response:
    return Response(url=url, status=302, headers={"location": location}, body=b"")


def test_checks_come_before_the_feed_and_the_bytes_are_hashed() -> None:
    site = FakeSite({FEED: (200, b"payload")})
    now = datetime(2026, 11, 30, tzinfo=UTC)

    snapshot = fetch_feed(FEED, site, clock=lambda: now)

    assert site.requested == [ROBOTS, TDMREP, FEED]
    assert snapshot.body == b"payload"
    assert snapshot.sha256 == hashlib.sha256(b"payload").hexdigest()
    assert snapshot.fetched_at == now
    assert len(snapshot.access_checks) == 3


def test_refused_robots_means_no_further_request() -> None:
    site = FakeSite({ROBOTS: (200, b"<html>Request Rejected</html>"), FEED: (200, b"x")})

    with pytest.raises(AccessRefusedError):
        fetch_feed(FEED, site)

    assert site.requested == [ROBOTS]


def test_reservation_means_the_feed_is_not_requested() -> None:
    site = FakeSite({TDMREP: (200, b'[{"tdm-reservation": 1}]'), FEED: (200, b"x")})

    with pytest.raises(AccessRefusedError):
        fetch_feed(FEED, site)

    assert site.requested == [ROBOTS, TDMREP]


@pytest.mark.parametrize(
    "location", ["https://elsewhere.invalid/feed.xml", "http://example.invalid/data/feed.xml"]
)
def test_redirect_to_another_host_or_scheme_is_not_followed(location: str) -> None:
    site = FakeSite({FEED: redirect(FEED, location)})

    with pytest.raises(FetchError, match="refused a redirect"):
        fetch_feed(FEED, site)

    assert site.requested == [ROBOTS, TDMREP, FEED]


def test_same_host_redirect_is_checked_against_robots_first() -> None:
    blocked = f"{ROOT}/private/feed.xml"
    site = FakeSite(
        {
            ROBOTS: (200, b"User-agent: *\nDisallow: /private/\n"),
            FEED: redirect(FEED, "/private/feed.xml"),
            blocked: (200, b"x"),
        }
    )

    with pytest.raises(AccessRefusedError):
        fetch_feed(FEED, site)

    assert blocked not in site.requested


def test_redirect_loop_ends() -> None:
    site = FakeSite({FEED: redirect(FEED, FEED)})

    with pytest.raises(FetchError, match="too many redirects"):
        fetch_feed(FEED, site)


@pytest.mark.parametrize("status", [204, 403, 404, 500])
def test_feed_must_answer_200(status: int) -> None:
    with pytest.raises(FetchError, match=f"HTTP {status}"):
        fetch_feed(FEED, FakeSite({FEED: (status, b"")}))


class _Handler(BaseHTTPRequestHandler):
    agents: list[str] = []  # noqa: RUF012

    def do_GET(self) -> None:
        self.agents.append(self.headers.get("User-Agent", ""))
        if self.path == "/moved":
            self.send_response(302)
            self.send_header("Location", "/target")
            self.end_headers()
        elif self.path == "/short":
            self.send_response(200)
            self.send_header("Content-Length", "100")
            self.end_headers()
            self.wfile.write(b"only this")
        else:
            self.send_response(404 if self.path == "/missing" else 200)
            self.end_headers()
            self.wfile.write(b"body")

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    _Handler.agents.clear()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def test_real_transport_never_follows_redirects_itself(server: str) -> None:
    response = send(f"{server}/moved")

    assert response.status == 302
    assert response.headers["location"] == "/target"
    assert len(_Handler.agents) == 1


def test_real_transport_returns_error_statuses_with_a_generic_name(server: str) -> None:
    assert send(f"{server}/missing").status == 404
    assert _Handler.agents == ["notice-feed-reader/0.1"]


def test_real_transport_rejects_a_truncated_response(server: str) -> None:
    with pytest.raises(FetchError, match=r"cut short|request failed"):
        send(f"{server}/short")


def test_real_transport_rejects_other_schemes() -> None:
    with pytest.raises(FetchError, match="only http"):
        send("file:///etc/hostname")
