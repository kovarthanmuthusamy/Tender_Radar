"""No test may use a real Claude API key, even if one is set in the shell."""

import pytest


@pytest.fixture(autouse=True)
def _no_real_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


@pytest.fixture(autouse=True)
def no_real_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    """Retries and pauses must never make a test wait."""
    import time

    monkeypatch.setattr(time, "sleep", lambda seconds: None)
