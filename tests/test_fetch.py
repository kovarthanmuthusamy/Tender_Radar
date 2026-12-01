import hashlib
import threading
import time
from collections.abc import Iterator
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from synthetic import FakeSite
from tender_radar.collect import transport
from tender_radar.collect.fetch import fetch_feed
from tender_radar.collect.transport import Post, Response, send
from tender_radar.core.errors import AccessRefusedError, FetchError

ROOT = "https://example.invalid"
ROBOTS = f"{ROOT}/robots.txt"
TDMREP = f"{ROOT}/.well-known/tdmrep.json"
FEED = f"{ROOT}/data/feed.xml"
POSTED = Post("application/json;charset=utf-8", b'{"synthetic": true}')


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


def test_a_post_is_sent_only_after_the_same_checks() -> None:
    site = FakeSite({FEED: (200, b"payload")})

    snapshot = fetch_feed(FEED, site, post=POSTED)

    assert site.requested == [ROBOTS, TDMREP, FEED]
    assert site.posted == [(FEED, POSTED)]
    assert snapshot.sent == POSTED
    assert len(snapshot.access_checks) == 3


def test_a_plain_fetch_records_that_nothing_was_posted() -> None:
    site = FakeSite({FEED: (200, b"payload")})

    assert fetch_feed(FEED, site).sent is None
    assert site.posted == []


@pytest.mark.parametrize(
    "refusal",
    [
        {ROBOTS: (200, b"User-agent: *\nDisallow: /data/\n")},
        {TDMREP: (200, b'[{"tdm-reservation": 1}]')},
    ],
    ids=["robots.txt", "tdmrep.json"],
)
def test_a_refusal_means_nothing_is_posted(refusal: dict[str, tuple[int, bytes]]) -> None:
    site = FakeSite({FEED: (200, b"x"), **refusal})

    with pytest.raises(AccessRefusedError):
        fetch_feed(FEED, site, post=POSTED)

    assert site.posted == []


def test_a_redirected_post_is_not_followed() -> None:
    site = FakeSite({FEED: redirect(FEED, "/data/elsewhere.xml")})

    with pytest.raises(FetchError, match="HTTP 302"):
        fetch_feed(FEED, site, post=POSTED)

    assert site.requested == [ROBOTS, TDMREP, FEED]


def test_an_opt_out_header_on_a_posted_reply_stops_the_run() -> None:
    reply = Response(FEED, 200, {"tdm-reservation": "1"}, b"x")

    with pytest.raises(AccessRefusedError):
        fetch_feed(FEED, FakeSite({FEED: reply}), post=POSTED)


class _Handler(BaseHTTPRequestHandler):
    agents: list[str] = []  # noqa: RUF012
    posts: list[dict[str, object]] = []  # noqa: RUF012

    def do_POST(self) -> None:
        self.posts.append(
            {
                "path": self.path,
                "agent": self.headers.get("User-Agent"),
                "type": self.headers.get("Content-Type"),
                "cookie": self.headers.get("Cookie"),
                "body": self.rfile.read(int(self.headers["Content-Length"])),
            }
        )
        if self.path == "/moved":
            self.send_response(302)
            self.send_header("Location", "/target")
            self.end_headers()
            return
        if self.path == "/slow":
            time.sleep(0.6)
        self.send_response(200)
        if self.path.startswith("/cut"):
            # A chunked reply that stops early, with no final empty chunk.
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            self.wfile.write(b"4\r\nbody\r\n" if self.path == "/cut-between" else b"a\r\nbody")
            return
        self.end_headers()
        self.wfile.write(b"body")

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
            if self.path == "/cookie":
                self.send_header("Set-Cookie", "session=synthetic")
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
    _Handler.posts.clear()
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


def test_real_transport_posts_the_body_with_a_generic_name(server: str) -> None:
    assert send(f"{server}/list", POSTED).body == b"body"
    assert _Handler.posts == [
        {
            "path": "/list",
            "agent": "notice-feed-reader/0.1",
            "type": "application/json;charset=utf-8",
            "cookie": None,
            "body": b'{"synthetic": true}',
        }
    ]


def test_real_transport_never_sends_a_cookie_back(server: str) -> None:
    assert "set-cookie" in send(f"{server}/cookie").headers

    send(f"{server}/list", POSTED)

    assert _Handler.posts[0]["cookie"] is None


def test_real_transport_does_not_follow_a_redirected_post(server: str) -> None:
    assert send(f"{server}/moved", POSTED).status == 302
    assert [post["path"] for post in _Handler.posts] == ["/moved"]
    assert _Handler.agents == []


@pytest.mark.parametrize("path", ["cut-inside", "cut-between"])
def test_real_transport_rejects_a_cut_off_chunked_response(server: str, path: str) -> None:
    with pytest.raises(FetchError, match="request failed"):
        send(f"{server}/{path}", POSTED)


def test_real_transport_limits_the_size_of_a_posted_reply(
    server: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(transport, "MAX_BYTES", 3)

    with pytest.raises(FetchError, match="larger than 3 bytes"):
        send(f"{server}/list", POSTED)


def test_a_post_may_wait_longer_than_a_get(server: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(transport, "TIMEOUT_SECONDS", 0.2)

    assert send(f"{server}/slow", POSTED).body == b"body"


def test_real_transport_rejects_other_schemes() -> None:
    with pytest.raises(FetchError, match="only http"):
        send("file:///etc/hostname")


def test_a_source_request_is_retried_only_after_no_answer_or_a_server_error() -> None:
    from tender_radar.collect.transport import Response, retrying
    from tender_radar.core.errors import FetchError

    replies: list[object] = [
        FetchError("timed out"),
        Response("u", 503, {}, b""),
        Response("u", 200, {}, b"ok"),
    ]
    waits: list[float] = []

    def flaky(url: str, post: object = None) -> Response:
        item = replies.pop(0)
        if isinstance(item, Exception):
            raise item
        assert isinstance(item, Response)
        return item

    assert retrying(flaky, waits.append)("u").status == 200
    assert waits == [10.0, 30.0]

    refused = [Response("u", 403, {}, b"")]
    assert retrying(lambda u, p=None: refused.pop(0), waits.append)("u").status == 403
    assert waits == [10.0, 30.0]

    def down(url: str, post: object = None) -> Response:
        raise FetchError("down")

    waits.clear()
    try:
        retrying(down, waits.append)("u")
    except FetchError:
        pass
    else:
        raise AssertionError("expected FetchError")
    assert waits == [10.0, 30.0, 60.0]
