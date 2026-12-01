import pytest

from tender_radar.collect.access import check_headers, check_robots, check_tdmrep
from tender_radar.collect.transport import Response
from tender_radar.core.errors import AccessRefusedError

TARGET = "https://example.invalid/data/feed.xml"


def reply(status: int, body: str = "") -> Response:
    return Response(url=TARGET, status=status, headers={}, body=body.encode())


@pytest.mark.parametrize(
    "response",
    [
        reply(404, "<html>Not found</html>"),
        reply(410),
        reply(200, ""),
        reply(200, "# only a comment\n"),
        reply(200, "User-agent: *\nDisallow:\n"),
        reply(200, "User-agent: *\nDisallow: /private/\n"),
        reply(200, "User-agent: Googlebot\nDisallow: /\n"),
        reply(200, "User-agent: *\nContent-Signal: search=yes\nAllow: /\n"),
        reply(200, "User-agent: *\nDisallow: /*.pdf$\n"),
    ],
)
def test_robots_that_allow_the_feed(response: Response) -> None:
    assert check_robots(response, TARGET).startswith("robots.txt:")


@pytest.mark.parametrize(
    ("response", "reason"),
    [
        (reply(403), "HTTP 403"),
        (reply(500), "HTTP 500"),
        (reply(200, "<html><title>Request Rejected</title></html>"), "not a rules file"),
        (reply(200, '{"error": "REQUEST_BLOCKED"}'), "not a rules file"),
        (reply(200, "Access denied"), "not a rules file"),
        (reply(200, "User-agent: *\nDisallow: /\n"), "disallows"),
        (reply(200, "User-agent : *\nDisallow: /data/\n"), "disallows"),
        (reply(200, "User-agent: *\nDisallow: /*.xml$\n"), "disallows"),
        (reply(200, "User-agent: *\nAllow: /\nDisallow: /data/\n"), "disallows"),
        (reply(200, "User-agent: notice-feed-reader\nDisallow: /data\n"), "disallows"),
        (reply(200, "User-agent: GPTBot\nUser-agent: Other\nDisallow: /\n"), "AI crawler"),
        (reply(200, "User-agent: ClaudeBot\nDisallow: /somewhere\n"), "AI crawler"),
        (reply(200, "User-agent: *\nContent-Signal: search=yes,ai-train=no\n"), "opt-out"),
    ],
)
def test_robots_that_stop_the_run(response: Response, reason: str) -> None:
    with pytest.raises(AccessRefusedError, match=reason):
        check_robots(response, TARGET)


@pytest.mark.parametrize(
    "response",
    [reply(404), reply(200, "<!doctype html>"), reply(200, '[{"tdm-reservation": 0}]')],
)
def test_tdmrep_without_a_reservation(response: Response) -> None:
    assert check_tdmrep(response).startswith("tdmrep.json:")


@pytest.mark.parametrize(
    "response",
    [
        reply(403),
        reply(503),
        reply(200, '[{"location": "/", "tdm-reservation": 1}]'),
        reply(200, '{"policies": [{"tdm-reservation": "1"}]}'),
    ],
)
def test_tdmrep_that_stops_the_run(response: Response) -> None:
    with pytest.raises(AccessRefusedError):
        check_tdmrep(response)


@pytest.mark.parametrize(
    "headers",
    [
        {"tdm-reservation": "1"},
        {"x-robots-tag": "noai, noimageai"},
        {"content-signal": "ai-input=no"},
        {"content-usage": "train-ai=n"},
    ],
)
def test_opt_out_headers_stop_the_run(headers: dict[str, str]) -> None:
    with pytest.raises(AccessRefusedError):
        check_headers(headers)


def test_indexing_headers_do_not_stop_the_run() -> None:
    check_headers({"x-robots-tag": "unavailable_after: Friday, 25-Jan-30 08:00:00 JST"})
