"""Search terms for each language, read from an editable file and matched against notices."""

import tomllib
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from tender_radar.errors import ProfileError
from tender_radar.notice import SourceText

LISTS = ("core", "broader")


class Tier(StrEnum):
    CORE = "core"
    BROADER = "broader"


@dataclass(frozen=True)
class Hit:
    term: str
    field: str
    """The source field the term was found in, so the choice can be explained."""


@dataclass(frozen=True)
class TermMatch:
    tier: Tier
    """Core if any core term was found."""
    hits: tuple[Hit, ...]
    """Core hits first."""


@dataclass(frozen=True)
class LanguageTerms:
    core: tuple[str, ...]
    broader: tuple[str, ...]


def _comparable(text: str) -> str:
    # NFC makes Korean text typed as separate letters equal to the composed form.
    return unicodedata.normalize("NFC", text).casefold()


@dataclass(frozen=True)
class SearchTerms:
    by_language: Mapping[str, LanguageTerms]

    def require(self, languages: Iterable[str]) -> None:
        """Searching a language without terms would silently hide its tenders."""
        missing = sorted(set(languages) - set(self.by_language))
        if missing:
            raise ProfileError(f"the product profile has no search terms for: {', '.join(missing)}")

    def match(self, texts: Iterable[SourceText]) -> TermMatch | None:
        """Check each text with the terms for its language. Codes are skipped."""
        core: list[Hit] = []
        broader: list[Hit] = []
        for text in texts:
            if text.language is None:
                continue
            self.require([text.language])
            terms = self.by_language[text.language]
            value = _comparable(text.value)
            core += [Hit(term, text.field) for term in terms.core if _comparable(term) in value]
            broader += [
                Hit(term, text.field) for term in terms.broader if _comparable(term) in value
            ]
        if not core and not broader:
            return None
        return TermMatch(Tier.CORE if core else Tier.BROADER, tuple(core + broader))


def _term_list(table: dict[str, object], name: str, where: str) -> tuple[str, ...]:
    value = table.get(name)
    if not isinstance(value, list):
        raise ProfileError(f"{where}.{name} must be a list")
    terms = []
    for term in value:
        # A blank term would match every notice.
        if not isinstance(term, str) or not term.strip():
            raise ProfileError(f"{where}.{name} has a blank or non-text term")
        terms.append(term)
    return tuple(terms)


def _language_terms(table: object, where: str) -> LanguageTerms:
    if not isinstance(table, dict):
        raise ProfileError(f"{where} must be a table")
    unknown = sorted(set(table) - set(LISTS))
    if unknown:
        raise ProfileError(f"{where} has unknown keys: {', '.join(unknown)}")
    core, broader = (_term_list(table, name, where) for name in LISTS)
    if not core:
        raise ProfileError(f"{where}.core must not be empty")
    comparable = [_comparable(term) for term in core + broader]
    if len(set(comparable)) != len(comparable):
        raise ProfileError(f"{where} lists a term twice")
    return LanguageTerms(core, broader)


def load_search_terms(path: Path) -> SearchTerms:
    try:
        document = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise ProfileError(f"{path}: cannot read the product profile ({error})") from error
    tables = document.get("search_terms")
    if not isinstance(tables, dict) or not tables:
        raise ProfileError(f"{path}: the [search_terms.<language>] tables are missing")
    return SearchTerms(
        {
            language: _language_terms(table, f"{path}: search_terms.{language}")
            for language, table in tables.items()
        }
    )
