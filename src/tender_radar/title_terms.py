"""Screening terms, read from an editable file and matched against notice titles."""

import tomllib
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from tender_radar.errors import ProfileError

LISTS = ("core", "broader")


class Tier(StrEnum):
    CORE = "core"
    BROADER = "broader"


@dataclass(frozen=True)
class TitleMatch:
    tier: Tier
    """Core if any core term matched."""
    terms: tuple[str, ...]
    """Every term found in the title, core terms first, so the choice can be explained."""


def _comparable(text: str) -> str:
    # NFC makes Korean text typed as separate letters equal to the composed form.
    return unicodedata.normalize("NFC", text).casefold()


@dataclass(frozen=True)
class TitleTerms:
    core: tuple[str, ...]
    broader: tuple[str, ...]

    def match(self, title: str) -> TitleMatch | None:
        text = _comparable(title)

        def found(terms: Sequence[str]) -> tuple[str, ...]:
            return tuple(term for term in terms if _comparable(term) in text)

        core, broader = found(self.core), found(self.broader)
        if not core and not broader:
            return None
        return TitleMatch(Tier.CORE if core else Tier.BROADER, core + broader)


def _term_list(table: dict[str, object], name: str, path: Path) -> tuple[str, ...]:
    value = table.get(name)
    if not isinstance(value, list):
        raise ProfileError(f"{path}: title_terms.{name} must be a list")
    terms = []
    for term in value:
        # A blank term would match every title.
        if not isinstance(term, str) or not term.strip():
            raise ProfileError(f"{path}: title_terms.{name} has a blank or non-text term")
        terms.append(term)
    return tuple(terms)


def load_title_terms(path: Path) -> TitleTerms:
    try:
        document = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise ProfileError(f"{path}: cannot read the product profile ({error})") from error
    table = document.get("title_terms")
    if not isinstance(table, dict):
        raise ProfileError(f"{path}: the [title_terms] table is missing")
    unknown = sorted(set(table) - set(LISTS))
    if unknown:
        raise ProfileError(f"{path}: unknown keys in [title_terms]: {', '.join(unknown)}")
    core, broader = (_term_list(table, name, path) for name in LISTS)
    if not core:
        raise ProfileError(f"{path}: title_terms.core must not be empty")
    comparable = [_comparable(term) for term in core + broader]
    if len(set(comparable)) != len(comparable):
        raise ProfileError(f"{path}: a title term is listed twice")
    return TitleTerms(core, broader)
