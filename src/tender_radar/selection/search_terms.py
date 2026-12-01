"""Search terms for each language, read from an editable file and matched against notices.

Terms in Latin letters must start a word, so "GIS" is not found in "DGIST". Terms written
in capitals, such as GIS or MCC, must also end one. A term can have an ignore rule: its hit
is dropped when the same text has one of the rule's words, or when every voltage the text
states is above the rule's limit. Every dropped hit is reported with its reason.
"""

import re
import tomllib
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from tender_radar.core.errors import ProfileError
from tender_radar.core.notice import SourceText

LISTS = ("core", "broader")
LATIN = re.compile(r"[A-Za-z0-9 /&.-]+")
KILOVOLTS = re.compile(r"(\d+(?:\.\d+)?)\s*kv", re.IGNORECASE)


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
    """Which search terms matched a notice, and whether any is a core term."""

    tier: Tier
    """Core if any core term was found."""
    hits: tuple[Hit, ...]
    """Core hits first."""
    ignored: tuple[str, ...] = ()
    """Hits dropped by an ignore rule, each with its reason."""


@dataclass(frozen=True)
class IgnoreRule:
    words: tuple[str, ...] = ()
    above_kv: float | None = None
    """Drop the hit when every voltage the text states is above this."""


@dataclass(frozen=True)
class LanguageTerms:
    core: tuple[str, ...]
    broader: tuple[str, ...]
    ignore: Mapping[str, IgnoreRule] = field(default_factory=dict)


def _comparable(text: str) -> str:
    # NFC makes Korean text typed as separate letters equal to the composed form.
    return unicodedata.normalize("NFC", text).casefold()


def found(term: str, text: str) -> bool:
    """Whether `term` is in `text`, ignoring case, with the word rules for Latin terms."""
    wanted, value = _comparable(term), _comparable(text)
    if not LATIN.fullmatch(term):
        return wanted in value
    end = r"(?![a-z0-9])" if term.isupper() else ""
    return re.search(r"(?<![a-z0-9])" + re.escape(wanted) + end, value) is not None


def _why_ignored(term: str, rule: IgnoreRule, text: str) -> str | None:
    """Why an ignore rule drops this hit, or None if it does not."""
    for word in rule.words:
        if found(word, text):
            return f"{term}: ignored because the text has {word!r}"
    if rule.above_kv is not None:
        stated = [
            float(number) for number in KILOVOLTS.findall(unicodedata.normalize("NFKC", text))
        ]
        if stated and min(stated) > rule.above_kv:
            return f"{term}: ignored because every voltage stated is above {rule.above_kv:g} kV"
    return None


@dataclass(frozen=True)
class SearchTerms:
    """The search terms for every language, with their ignore rules."""

    by_language: Mapping[str, LanguageTerms]

    def require(self, languages: Iterable[str]) -> None:
        """Searching a language without terms would silently hide its tenders."""
        missing = sorted(set(languages) - set(self.by_language))
        if missing:
            raise ProfileError(f"the product profile has no search terms for: {', '.join(missing)}")

    def check(self, texts: Iterable[SourceText]) -> tuple[TermMatch | None, tuple[str, ...]]:
        """The match, if any, and every hit an ignore rule dropped. Codes are skipped."""
        core: list[Hit] = []
        broader: list[Hit] = []
        ignored: list[str] = []
        for text in texts:
            if text.language is None:
                continue
            self.require([text.language])
            terms = self.by_language[text.language]
            for names, hits in ((terms.core, core), (terms.broader, broader)):
                for term in names:
                    if not found(term, text.value):
                        continue
                    rule = terms.ignore.get(term)
                    why = _why_ignored(term, rule, text.value) if rule else None
                    if why:
                        ignored.append(f"{why} ({text.field})")
                    else:
                        hits.append(Hit(term, text.field))
        if not core and not broader:
            return None, tuple(ignored)
        tier = Tier.CORE if core else Tier.BROADER
        return TermMatch(tier, tuple(core + broader), tuple(ignored)), tuple(ignored)

    def match(self, texts: Iterable[SourceText]) -> TermMatch | None:
        return self.check(texts)[0]


def _term_list(table: dict[str, object], name: str, where: str) -> tuple[str, ...]:
    """One list of terms from the profile; it must not be empty."""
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


def _ignore_rules(table: object, terms: tuple[str, ...], where: str) -> dict[str, IgnoreRule]:
    """The ignore rules for one language's terms."""
    if table is None:
        return {}
    if not isinstance(table, dict):
        raise ProfileError(f"{where}.ignore must be a table")
    rules = {}
    for term, rule in table.items():
        place = f"{where}.ignore.{term}"
        if term not in terms:
            raise ProfileError(f"{place}: {term!r} is not one of the language's terms")
        if not isinstance(rule, dict) or set(rule) - {"words", "above_kv"}:
            raise ProfileError(f"{place} may only have words and above_kv")
        words = _term_list(rule, "words", place) if "words" in rule else ()
        limit = rule.get("above_kv")
        if limit is not None and (
            isinstance(limit, bool) or not isinstance(limit, int | float) or limit <= 0
        ):
            raise ProfileError(f"{place}.above_kv must be a positive number")
        if not words and limit is None:
            raise ProfileError(f"{place} needs words or above_kv")
        rules[term] = IgnoreRule(words, None if limit is None else float(limit))
    return rules


def _language_terms(table: object, where: str) -> LanguageTerms:
    """One language's core and broader terms and ignore rules."""
    if not isinstance(table, dict):
        raise ProfileError(f"{where} must be a table")
    unknown = sorted(set(table) - {*LISTS, "ignore"})
    if unknown:
        raise ProfileError(f"{where} has unknown keys: {', '.join(unknown)}")
    core, broader = (_term_list(table, name, where) for name in LISTS)
    if not core:
        raise ProfileError(f"{where}.core must not be empty")
    comparable = [_comparable(term) for term in core + broader]
    if len(set(comparable)) != len(comparable):
        raise ProfileError(f"{where} lists a term twice")
    return LanguageTerms(core, broader, _ignore_rules(table.get("ignore"), core + broader, where))


def load_search_terms(path: Path) -> SearchTerms:
    """Read config/product_profile.toml; a broken profile stops the run."""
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
