"""Every request to Claude goes through here.

A reply that is not usable is never read as an answer: callers get a status and must treat
anything but OK as "not screened" or "not assessed". The API key is read only from the
ANTHROPIC_API_KEY environment variable and is never printed or saved.
"""

import datetime as dt
import hashlib
import json
import os
import time
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from tender_radar.core.errors import ProfileError

KEY_VARIABLE = "ANTHROPIC_API_KEY"
API_URL = "https://api.anthropic.com"
# Server-side retry on another model when a request is declined for policy reasons.
FALLBACK_BETA = "server-side-fallback-2026-07-01"
TIMEOUT_SECONDS = 600.0
PRICE_KINDS = ("input", "output", "cache_write", "cache_read")


@dataclass(frozen=True)
class ModelSettings:
    """How to call one Claude model, from config/model.toml."""

    model: str
    effort: str
    max_tokens: int
    spend_limit_usd: float
    prices: dict[str, float]
    """USD per million tokens, by kind."""
    prices_checked: str
    fallback: bool = True
    """Ask the server to retry on another model if a request is declined."""
    screening: "ModelSettings | None" = None
    """A different model for screening, if set. It shares this run's spending limit."""
    screen_only_new: bool = False
    """Screen only titles first published since the previous weekday."""


def _prices(table: Any) -> tuple[dict[str, float], str]:
    return {kind: float(table[kind]) for kind in PRICE_KINDS}, str(table["checked"])


def _flag(document: dict[str, Any], name: str, default: bool) -> bool:
    value = document.get(name, default)
    if not isinstance(value, bool):
        raise TypeError(f"{name} must be true or false")
    return value


def load_model_settings(path: Path) -> ModelSettings:
    """Read config/model.toml; a missing or wrong value stops the run."""
    try:
        document = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise ProfileError(f"{path}: cannot read the model settings ({error})") from error
    try:
        prices, checked = _prices(document["prices"])
        max_tokens = int(document["max_tokens"])
        spend_limit = float(document["spend_limit_usd"])
        screening = None
        only_new = False
        table = document.get("screening")
        if table is not None:
            if not isinstance(table, dict):
                raise TypeError("screening must be a table")
            screening_prices, screening_checked = _prices(table["prices"])
            screening = ModelSettings(
                model=str(table["model"]),
                effort=str(table["effort"]),
                max_tokens=max_tokens,
                spend_limit_usd=spend_limit,
                prices=screening_prices,
                prices_checked=screening_checked,
                fallback=_flag(table, "fallback", True),
            )
            only_new = _flag(table, "only_new", False)
        settings = ModelSettings(
            model=str(document["model"]),
            effort=str(document["effort"]),
            max_tokens=max_tokens,
            spend_limit_usd=spend_limit,
            prices=prices,
            prices_checked=checked,
            fallback=_flag(document, "fallback", True),
            screening=screening,
            screen_only_new=only_new,
        )
    except (KeyError, TypeError, ValueError) as error:
        raise ProfileError(f"{path}: missing or invalid model setting ({error!r})") from error
    if settings.max_tokens < 1 or settings.spend_limit_usd <= 0:
        raise ProfileError(f"{path}: max_tokens and spend_limit_usd must be above 0")
    every_price = [*settings.prices.values(), *(screening.prices.values() if screening else [])]
    if any(price < 0 for price in every_price):
        raise ProfileError(f"{path}: prices must not be negative")
    return settings


class Status(StrEnum):
    """How a request to Claude ended."""

    OK = "ok"
    REFUSED = "refused"
    CUT_OFF = "cut off"
    BAD_FORMAT = "wrong format"
    FAILED = "request failed"
    NOT_SENT = "not sent"


@dataclass(frozen=True)
class Reply:
    """One answer from Claude (or why there is none), with its cost and time."""

    status: Status
    answer: Any
    """The parsed JSON answer. None unless the status is OK."""
    detail: str
    """Why the status is not OK, for the report."""
    model: str | None
    """The model that served the reply."""
    fallback: bool
    """True if another model answered after a policy decline."""
    cost_usd: float
    seconds: float


class ClaudeError(Exception):
    """A request failed. `fatal` means every further request would fail the same way."""

    def __init__(self, message: str, *, fatal: bool) -> None:
        super().__init__(message)
        self.fatal = fatal


RawSend = Callable[[dict[str, Any]], dict[str, Any]]
"""Sends one request (keyword arguments for the Messages API) and returns the reply as a
plain dict. Raises ClaudeError."""


def estimate_cost(usage: dict[str, Any], prices: dict[str, float]) -> float:
    """From reported tokens. If attempts on several models are listed, every one is counted."""
    attempts = usage.get("iterations") or [usage]
    total = 0.0
    for part in attempts:
        total += (part.get("input_tokens") or 0) * prices["input"]
        total += (part.get("output_tokens") or 0) * prices["output"]
        total += (part.get("cache_creation_input_tokens") or 0) * prices["cache_write"]
        total += (part.get("cache_read_input_tokens") or 0) * prices["cache_read"]
    return total / 1_000_000


def _judge(raw: dict[str, Any]) -> tuple[Status, Any, str]:
    """Turn the raw API reply into a status and the parsed JSON answer."""
    stop = raw.get("stop_reason")
    if stop == "refusal":
        return Status.REFUSED, None, "Claude declined the request"
    if stop == "max_tokens":
        return Status.CUT_OFF, None, "the reply was cut off at the length limit"
    if stop != "end_turn":
        return Status.BAD_FORMAT, None, f"unexpected stop reason: {stop!r}"
    text = "".join(
        block.get("text", "") for block in raw.get("content") or [] if block.get("type") == "text"
    )
    try:
        return Status.OK, json.loads(text), ""
    except ValueError:
        return Status.BAD_FORMAT, None, "the reply is not valid JSON"


class Claude:
    """Sends requests one at a time, keeps the run's spending under its limit and records
    every request and reply in `log` (JSON lines) if given."""

    def __init__(
        self,
        settings: ModelSettings,
        send: RawSend,
        log: Path | None = None,
        clock: Callable[[], float] = time.monotonic,
        redact: Callable[[str], str] = lambda text: text,
    ) -> None:
        self.settings = settings
        self._send = send
        self._log = log
        self._clock = clock
        self._redact = redact
        self.spent_usd = 0.0
        self.requests = 0
        self.cache_writes = 0
        """Input tokens written to the prompt cache in this run."""
        self.cache_reads = 0
        """Input tokens read from the prompt cache in this run, at a fraction of the price."""
        self.stopped: str | None = None
        """Why no further request will be sent, once that is so."""

    def ask(
        self,
        purpose: str,
        system: str,
        user: str,
        schema: dict[str, Any],
        use: ModelSettings | None = None,
    ) -> Reply:
        """`purpose` labels the request in the record, for example "screening batch 3".
        `use` picks another model for this request; the run's spending limit still applies."""
        model = use or self.settings
        # Stop for good once the run's spending limit is reached or a fatal error happened.
        if self.stopped is None and self.spent_usd >= self.settings.spend_limit_usd:
            self.stopped = (
                f"spending limit of ${self.settings.spend_limit_usd:.2f} for this run reached"
            )
        if self.stopped is not None:
            return self._unsent(self.stopped)
        # Structured output: Claude must answer in exactly this JSON schema.
        request: dict[str, Any] = {
            "model": model.model,
            "max_tokens": model.max_tokens,
            # The instructions are the same for every request of a kind, so they are cached:
            # later requests read them back at a fraction of the input price. The default
            # 5-minute cache stays warm because a run sends its requests seconds apart.
            "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            "output_config": {
                "effort": model.effort,
                "format": {"type": "json_schema", "schema": schema},
            },
            "messages": [{"role": "user", "content": user}],
        }
        if model.fallback:
            # If the model declines on policy grounds, the API may answer with another model.
            request |= {"betas": [FALLBACK_BETA], "fallbacks": "default"}
        started = self._clock()
        self.requests += 1
        try:
            raw = self._send(request)
        except ClaudeError as error:
            message = self._redact(str(error))
            if error.fatal:
                self.stopped = f"Claude requests stopped: {message}"
            seconds = round(self._clock() - started, 2)
            reply = Reply(Status.FAILED, None, message, None, False, 0.0, seconds)
            self._record(purpose, request, None, reply)
            return reply
        # The cost is an estimate from the token counts and config/model.toml's prices.
        usage = raw.get("usage") or {}
        cost = estimate_cost(usage, model.prices)
        self.spent_usd += cost
        for part in usage.get("iterations") or [usage]:
            self.cache_writes += part.get("cache_creation_input_tokens") or 0
            self.cache_reads += part.get("cache_read_input_tokens") or 0
        status, answer, detail = _judge(raw)
        reply = Reply(
            status=status,
            answer=answer,
            detail=detail,
            model=raw.get("model"),
            fallback=any(
                part.get("type") == "fallback_message" for part in usage.get("iterations") or []
            ),
            cost_usd=cost,
            seconds=round(self._clock() - started, 2),
        )
        self._record(purpose, request, raw, reply)
        return reply

    def _unsent(self, why: str) -> Reply:
        return Reply(Status.NOT_SENT, None, why, None, False, 0.0, 0.0)

    def _record(
        self, purpose: str, request: dict[str, Any], raw: dict[str, Any] | None, reply: Reply
    ) -> None:
        """Append the request and the reply to claude.jsonl, so every answer is traceable."""
        if self._log is None:
            return
        entry = {
            "at": dt.datetime.now(dt.UTC).isoformat(),
            "purpose": purpose,
            "status": reply.status,
            "detail": reply.detail,
            "cost_usd": reply.cost_usd,
            "seconds": reply.seconds,
            "request": request,
            "reply": raw,
        }
        text = self._redact(json.dumps(entry, ensure_ascii=False))
        with self._log.open("a", encoding="utf-8") as handle:
            handle.write(text + "\n")


def anthropic_sender(key: str) -> RawSend:  # pragma: no cover
    """The real connection, through the official SDK. Not used by the tests."""
    import anthropic

    client = anthropic.Anthropic(api_key=key, base_url=API_URL, timeout=TIMEOUT_SECONDS)
    fatal = (
        anthropic.AuthenticationError,
        anthropic.PermissionDeniedError,
        anthropic.NotFoundError,
        anthropic.BadRequestError,
    )

    def send(request: dict[str, Any]) -> dict[str, Any]:
        """Send one request and return the raw reply as a dictionary."""
        try:
            response = client.beta.messages.create(**request)
        except fatal as error:
            raise ClaudeError(f"{type(error).__name__}: {error}", fatal=True) from error
        except anthropic.APIError as error:
            raise ClaudeError(f"{type(error).__name__}: {error}", fatal=False) from error
        return {**response.to_dict(mode="json"), "request_id": response._request_id}

    return send


FILE_MODEL = "answered from files (test mode, not a Claude model)"


def file_sender(folder: Path) -> RawSend:
    """Test mode: nothing is sent. Each request is saved as requests/<key>.json and its answer
    is read from replies/<key>.json, where <key> comes from the request's SHA-256. A missing
    reply fails that request like any failed request, so the run says what is missing; answer
    the waiting files and run again."""
    requests, replies = folder / "requests", folder / "replies"

    def send(request: dict[str, Any]) -> dict[str, Any]:
        """Send one request and return the raw reply as a dictionary."""
        text = json.dumps(request, ensure_ascii=False, sort_keys=True)
        key = hashlib.sha256(text.encode()).hexdigest()[:16]
        reply = replies / f"{key}.json"
        if not reply.exists():
            requests.mkdir(parents=True, exist_ok=True)
            (requests / f"{key}.json").write_text(
                json.dumps(request, ensure_ascii=False, indent=1), encoding="utf-8"
            )
            raise ClaudeError(f"no reply file yet for request {key}", fatal=False)
        try:
            answer = json.loads(reply.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError) as error:
            raise ClaudeError(f"unreadable reply file {key}: {error}", fatal=False) from error
        return {
            "model": request["model"],
            "stop_reason": "end_turn",
            "request_id": f"file-{key}",
            "content": [{"type": "text", "text": json.dumps(answer, ensure_ascii=False)}],
            "usage": {"input_tokens": 0, "output_tokens": 0},
        }

    return send


def from_environment(settings: ModelSettings, log: Path | None = None) -> Claude | None:
    """None if the key is not set: the caller must report that Claude steps were skipped."""
    key = os.environ.get(KEY_VARIABLE, "").strip()
    if not key:
        return None
    # Nothing in the environment may redirect the key or log requests with it.
    for name in ("ANTHROPIC_LOG", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_CUSTOM_HEADERS"):
        os.environ.pop(name, None)
    return Claude(
        settings, anthropic_sender(key), log, redact=lambda text: text.replace(key, "[hidden]")
    )
