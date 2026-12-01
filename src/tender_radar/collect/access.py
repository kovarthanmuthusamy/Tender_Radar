"""Checks run before and while fetching a source.

The rules are intentionally stricter than the robots.txt standard: `Allow` lines never
override a matching `Disallow`, and any AI opt-out stops the run.
"""

import json
import re
from collections.abc import Mapping
from urllib.parse import urlsplit

from tender_radar.collect.transport import USER_AGENT, Response
from tender_radar.core.errors import AccessRefusedError

AI_AGENTS = (
    "anthropic-ai",
    "applebot-extended",
    "bytespider",
    "ccbot",
    "chatgpt-user",
    "claude-searchbot",
    "claude-user",
    "claude-web",
    "claudebot",
    "cohere-ai",
    "google-extended",
    "gptbot",
    "meta-externalagent",
    "oai-searchbot",
    "perplexity-user",
    "perplexitybot",
)
RULE_FIELDS = ("user-agent", "disallow", "allow", "sitemap", "crawl-delay", "content-signal")
ABSENT = frozenset({404, 410})
AI_OPT_OUT = re.compile(r"\b(ai-train|ai-input)\s*=\s*no\b|\btrain-ai\s*=\s*n\b", re.IGNORECASE)


def _rule_lines(text: str) -> list[tuple[str, str]]:
    """robots.txt as (field, value) pairs, with comments removed."""
    lines = []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" in line:
            field, value = line.split(":", 1)
            lines.append((field.strip().lower(), value.strip()))
    return lines


def _groups(lines: list[tuple[str, str]]) -> list[tuple[list[str], list[str]]]:
    """Return (user agents, disallow patterns) for each group."""
    groups: list[tuple[list[str], list[str]]] = []
    collecting_agents = False
    for field, value in lines:
        if field == "user-agent":
            if not collecting_agents:
                groups.append(([], []))
            groups[-1][0].append(value.lower())
            collecting_agents = True
        elif field in {"allow", "disallow", "crawl-delay"}:
            collecting_agents = False
            if field == "disallow" and value and groups:
                groups[-1][1].append(value)
    return groups


def _matches(pattern: str, path: str) -> bool:
    anchored = pattern.endswith("$")
    parts = pattern.removesuffix("$").split("*")
    regex = ".*".join(re.escape(part) for part in parts) + ("$" if anchored else "")
    return re.match(regex, path) is not None


def check_robots(response: Response, target_url: str) -> str:
    """Judge a robots.txt response for `target_url`. Raise if we must not fetch it."""
    if response.status in ABSENT:
        return f"robots.txt: HTTP {response.status}, no rules file"
    if response.status != 200:
        raise AccessRefusedError(f"robots.txt returned HTTP {response.status}")
    text = response.body.decode("utf-8-sig", errors="replace")
    lines = _rule_lines(text)
    looks_like_page = text.lstrip().startswith(("<", "{"))
    has_content = any(line.split("#", 1)[0].strip() for line in text.splitlines())
    if looks_like_page or (has_content and not any(f in RULE_FIELDS for f, _ in lines)):
        raise AccessRefusedError("robots.txt response is not a rules file (possibly a block page)")
    for field, value in lines:
        if field == "content-signal" and AI_OPT_OUT.search(value):
            raise AccessRefusedError(f"robots.txt has an AI opt-out: Content-Signal: {value}")

    parts = urlsplit(target_url)
    path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    our_agent = USER_AGENT.split("/")[0].lower()
    for agents, disallowed in _groups(lines):
        blocked_ai = [agent for agent in agents if agent in AI_AGENTS]
        if blocked_ai and disallowed:
            raise AccessRefusedError(f"robots.txt blocks an AI crawler: {', '.join(blocked_ai)}")
        if "*" in agents or our_agent in agents:
            for pattern in disallowed:
                if _matches(pattern, path):
                    raise AccessRefusedError(f"robots.txt disallows {path}: Disallow: {pattern}")
    return "robots.txt: rules file read, no rule stops this request"


def _has_reservation(value: object) -> bool:
    """Whether tdmrep.json reserves text and data mining rights anywhere."""
    if isinstance(value, dict):
        if str(value.get("tdm-reservation")) == "1":
            return True
        return any(_has_reservation(item) for item in value.values())
    if isinstance(value, list):
        return any(_has_reservation(item) for item in value)
    return False


def check_tdmrep(response: Response) -> str:
    """Judge a /.well-known/tdmrep.json response (text and data mining reservation)."""
    if response.status in ABSENT:
        return f"tdmrep.json: HTTP {response.status}, no reservation file"
    if response.status != 200:
        raise AccessRefusedError(f"tdmrep.json returned HTTP {response.status}")
    try:
        document = json.loads(response.body.decode("utf-8-sig"))
    except ValueError:
        return "tdmrep.json: response is not JSON, no reservation file"
    if _has_reservation(document):
        raise AccessRefusedError("tdmrep.json reserves text and data mining rights")
    return "tdmrep.json: file read, no reservation"


def check_headers(headers: Mapping[str, str]) -> str:
    """Judge opt-out signals sent with the data itself."""
    if headers.get("tdm-reservation", "").strip().startswith("1"):
        raise AccessRefusedError("response header reserves text and data mining rights")
    if "noai" in headers.get("x-robots-tag", "").lower():
        raise AccessRefusedError("X-Robots-Tag header opts out of AI use")
    for name in ("content-signal", "content-usage"):
        if AI_OPT_OUT.search(headers.get(name, "")):
            raise AccessRefusedError(f"{name} header opts out of AI use")
    return "response headers: no opt-out signal recognised"
