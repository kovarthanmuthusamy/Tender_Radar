"""Claude is replaced by fake replies here. No test sends a request."""

import json
from pathlib import Path
from typing import Any

import pytest

from tender_radar.assess import llm
from tender_radar.assess.llm import Claude, ClaudeError, ModelSettings, Status
from tender_radar.core.errors import ProfileError

PROJECT_SETTINGS = Path(__file__).parents[1] / "config" / "model.toml"
PRICES = {"input": 2.0, "output": 10.0, "cache_write": 2.5, "cache_read": 0.1}
SETTINGS = ModelSettings("claude-test", "medium", 1000, 0.05, PRICES, "2000-01-01")
SCHEMA: dict[str, Any] = {"type": "object"}


def raw(text: str = '{"answer": 1}', stop: str = "end_turn", **usage: Any) -> dict[str, Any]:
    return {
        "model": "claude-test",
        "stop_reason": stop,
        "request_id": "req_test",
        "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": text}],
        "usage": {"input_tokens": 1000, "output_tokens": 100, **usage},
    }


class Fake:
    def __init__(self, *replies: dict[str, Any] | ClaudeError) -> None:
        self.replies = list(replies)
        self.sent: list[dict[str, Any]] = []

    def __call__(self, request: dict[str, Any]) -> dict[str, Any]:
        self.sent.append(request)
        reply = self.replies.pop(0)
        if isinstance(reply, ClaudeError):
            raise reply
        return reply


def ask(claude: Claude) -> llm.Reply:
    return claude.ask("test", "instructions", "tender text", SCHEMA)


def test_the_project_settings_load() -> None:
    settings = llm.load_model_settings(PROJECT_SETTINGS)
    assert settings.model == "claude-sonnet-5-5"
    assert settings.spend_limit_usd == 5.0
    assert settings.fallback is True
    assert settings.screening is not None
    assert settings.screening.model == "claude-haiku-5-5"
    assert settings.screening.fallback is False
    assert settings.screen_only_new is True


def test_another_model_can_be_used_for_one_request_under_the_same_limit() -> None:
    cheap = llm.ModelSettings(
        "claude-cheap", "low", 50, 99.0, {k: 1.0 for k in llm.PRICE_KINDS}, "x", fallback=False
    )
    fake = Fake(raw(), raw())
    claude = Claude(SETTINGS, fake)
    reply = claude.ask("test", "instructions", "tender text", SCHEMA, cheap)
    request = fake.sent[0]
    assert (request["model"], request["max_tokens"]) == ("claude-cheap", 50)
    assert request["output_config"]["effort"] == "low"
    assert "betas" not in request and "fallbacks" not in request
    assert reply.cost_usd == pytest.approx(1100 / 1_000_000)
    assert claude.spent_usd == reply.cost_usd
    ask(claude)
    assert fake.sent[1]["betas"] == [llm.FALLBACK_BETA]


def test_a_good_reply_is_parsed_and_costed_and_the_request_has_the_settings() -> None:
    fake = Fake(raw())
    reply = ask(Claude(SETTINGS, fake))
    assert reply.status is Status.OK
    assert reply.answer == {"answer": 1}
    assert reply.model == "claude-test"
    assert reply.cost_usd == pytest.approx((1000 * 2.0 + 100 * 10.0) / 1_000_000)
    request = fake.sent[0]
    assert request["model"] == "claude-test"
    assert request["output_config"]["effort"] == "medium"
    assert request["output_config"]["format"]["schema"] == SCHEMA
    assert request["messages"] == [{"role": "user", "content": "tender text"}]


@pytest.mark.parametrize(
    ("reply", "status"),
    [
        (raw("", "refusal"), Status.REFUSED),
        (raw('{"ans', "max_tokens"), Status.CUT_OFF),
        (raw("not json"), Status.BAD_FORMAT),
        (raw("{}", "pause_turn"), Status.BAD_FORMAT),
    ],
)
def test_an_unusable_reply_has_no_answer(reply: dict[str, Any], status: Status) -> None:
    result = ask(Claude(SETTINGS, Fake(reply)))
    assert result.status is status
    assert result.answer is None
    assert result.detail


def test_a_fallback_answer_is_marked_and_every_attempt_is_costed() -> None:
    iterations = [
        {"type": "message", "input_tokens": 1000, "output_tokens": 0},
        {"type": "fallback_message", "input_tokens": 1000, "output_tokens": 100},
    ]
    reply = ask(Claude(SETTINGS, Fake(raw(iterations=iterations))))
    assert reply.fallback
    assert reply.cost_usd == pytest.approx((2000 * 2.0 + 100 * 10.0) / 1_000_000)


def test_a_passing_failure_affects_one_request_only() -> None:
    claude = Claude(SETTINGS, Fake(ClaudeError("overloaded", fatal=False), raw()))
    assert ask(claude).status is Status.FAILED
    assert ask(claude).status is Status.OK


def test_a_fatal_failure_stops_every_further_request() -> None:
    fake = Fake(ClaudeError("invalid key", fatal=True), raw())
    claude = Claude(SETTINGS, fake)
    assert ask(claude).status is Status.FAILED
    later = ask(claude)
    assert later.status is Status.NOT_SENT
    assert "invalid key" in later.detail
    assert len(fake.sent) == 1


def test_nothing_is_sent_once_the_spending_limit_is_reached() -> None:
    # Each reply costs 0.003 USD; the limit is 0.05.
    fake = Fake(*[raw() for _ in range(30)])
    claude = Claude(SETTINGS, fake)
    statuses = [ask(claude).status for _ in range(30)]
    assert statuses.count(Status.OK) == 17
    assert set(statuses[17:]) == {Status.NOT_SENT}
    assert claude.stopped is not None and "spending limit" in claude.stopped
    assert len(fake.sent) == 17


def test_every_request_and_reply_is_recorded_without_the_key(tmp_path: Path) -> None:
    log = tmp_path / "claude.jsonl"
    secret = "sk-test-SECRET"  # noqa: S105 - a fake key for the redaction check
    fake = Fake(raw(), ClaudeError(f"bad key {secret}", fatal=True))
    claude = Claude(SETTINGS, fake, log, redact=lambda text: text.replace(secret, "[hidden]"))
    ask(claude)
    failed = ask(claude)
    assert secret not in failed.detail
    text = log.read_text(encoding="utf-8")
    assert secret not in text
    entries = [json.loads(line) for line in text.splitlines()]
    assert [entry["status"] for entry in entries] == ["ok", "request failed"]
    assert entries[0]["request"]["system"] == [
        {"type": "text", "text": "instructions", "cache_control": {"type": "ephemeral"}}
    ]
    assert entries[0]["reply"]["request_id"] == "req_test"


def test_without_a_key_there_is_no_client(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(llm.KEY_VARIABLE, raising=False)
    assert llm.from_environment(SETTINGS) is None
    monkeypatch.setenv(llm.KEY_VARIABLE, "  ")
    assert llm.from_environment(SETTINGS) is None


GOOD = 'model = "m"\neffort = "low"\nmax_tokens = 10\nspend_limit_usd = 1\n'
PRICES_TABLE = '[prices]\nchecked = "x"\ninput = 1\noutput = 1\ncache_write = 1\ncache_read = 1\n'


def test_good_settings_with_these_tables_load(tmp_path: Path) -> None:
    path = tmp_path / "model.toml"
    path.write_text(GOOD + PRICES_TABLE, encoding="utf-8")
    assert llm.load_model_settings(path).screening is None


@pytest.mark.parametrize(
    "text",
    [
        "not toml [",
        'model = "m"\neffort = "low"\nmax_tokens = 10\nspend_limit_usd = 1\n',
        'model = "m"\neffort = "low"\nmax_tokens = 0\nspend_limit_usd = 1\n'
        '[prices]\nchecked = "x"\ninput = 1\noutput = 1\ncache_write = 1\ncache_read = 1\n',
        GOOD + 'fallback = "yes"\n' + PRICES_TABLE,
        "screening = 1\n" + GOOD + PRICES_TABLE,
        GOOD + PRICES_TABLE + '[screening]\nmodel = "s"\neffort = "low"\n',
        GOOD
        + PRICES_TABLE
        + '[screening]\nmodel = "s"\neffort = "low"\nonly_new = 1\n'
        + PRICES_TABLE.replace("[prices]", "[screening.prices]"),
        GOOD
        + PRICES_TABLE
        + '[screening]\nmodel = "s"\neffort = "low"\n'
        + PRICES_TABLE.replace("[prices]", "[screening.prices]").replace("input = 1", "input = -1"),
    ],
)
def test_bad_settings_are_refused(tmp_path: Path, text: str) -> None:
    path = tmp_path / "model.toml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ProfileError):
        llm.load_model_settings(path)


def test_the_file_test_mode_saves_requests_and_reads_answers(tmp_path: Path) -> None:
    claude = Claude(SETTINGS, llm.file_sender(tmp_path))
    first = ask(claude)
    assert first.status is Status.FAILED
    (saved,) = (tmp_path / "requests").iterdir()
    assert json.loads(saved.read_text(encoding="utf-8"))["messages"][0]["content"] == "tender text"
    (tmp_path / "replies").mkdir()
    (tmp_path / "replies" / saved.name).write_text('{"answer": 1}', encoding="utf-8")
    second = ask(claude)
    assert second.status is Status.OK
    assert second.answer == {"answer": 1}
    assert second.cost_usd == 0.0
    (tmp_path / "replies" / saved.name).write_text("not json", encoding="utf-8")
    assert ask(claude).status is Status.FAILED


def test_the_instructions_are_cached_and_cache_tokens_are_counted_and_priced() -> None:
    fake = Fake(
        raw(cache_creation_input_tokens=2000),
        raw(cache_read_input_tokens=2000),
    )
    claude = Claude(SETTINGS, fake)
    first, second = ask(claude), ask(claude)
    (block,) = fake.sent[0]["system"]
    assert block == {
        "type": "text",
        "text": "instructions",
        "cache_control": {"type": "ephemeral"},
    }
    assert (claude.cache_writes, claude.cache_reads) == (2000, 2000)
    prices = SETTINGS.prices
    assert first.cost_usd - second.cost_usd == pytest.approx(
        2000 * (prices["cache_write"] - prices["cache_read"]) / 1_000_000
    )
