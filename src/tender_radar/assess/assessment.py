"""Claude describes each selected notice; code checks every quote and turns the answers into
facts and flags. decision.py turns them into the result and the fit class.

One request per notice. Claude never decides the outcome: decision.py does, from what is
here. An answer whose quote is not in the notice is treated as unclear, so it can never
exclude a notice. A requirement whose quote or numbers do not check out is left out and
listed as not verified.
"""

import json
import re
import tomllib
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from tender_radar.assess.llm import Claude, Status
from tender_radar.core.errors import ProfileError
from tender_radar.core.notice import Notice
from tender_radar.core.quotes import quoted_in
from tender_radar.selection.screening import Instructions, notice_text
from tender_radar.selection.search_terms import found

CATEGORIES = (
    "switchgear",
    "load_switch",
    "distribution_board",
    "power_monitoring",
    "electricity_meter",
    "protection_relay_or_panel",
    "substation_automation",
    "circuit_breaker",
    "motor_or_control_panel",
    "transformer",
    "cable_or_line",
    "generation_or_storage",
    "electrical_system_unspecified",
    "other_equipment",
    "unclear",
)
ITEM_KINDS = ("complete_equipment", "part_or_kit", "service", "unclear")
PURCHASES = (
    "direct_supply_stated",
    "direct_supply_inferred",
    "works_with_supply_stated",
    "works_supply_not_shown",
    "service_only",
    "unclear",
)
VOLTAGES = ("equipment", "site_or_system", "unclear", "none_stated")
REQUIREMENT_KINDS = (
    "quantity",
    "model_or_type_code",
    "bidder_limit",
    "contract_type",
    "delivery_place",
)
WORKS = ("works_with_supply_stated", "works_supply_not_shown")


def _object(properties: dict[str, Any]) -> dict[str, Any]:
    """A JSON schema object whose listed properties are all required."""
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def _choice(values: Sequence[str]) -> dict[str, Any]:
    return {"type": "string", "enum": list(values)}


TEXT = {"type": "string"}
SCHEMA = _object(
    {
        "equipment": {
            "type": "array",
            "items": _object({"category": _choice(CATEGORIES), "quote": TEXT}),
        },
        "item_kind": _object({"answer": _choice(ITEM_KINDS), "quote": TEXT}),
        "purchase_type": _object({"answer": _choice(PURCHASES), "quote": TEXT}),
        "voltage": _object({"describes": _choice(VOLTAGES), "quote": TEXT}),
        "title_requirements": {
            "type": "array",
            "items": _object({"kind": _choice(REQUIREMENT_KINDS), "value": TEXT, "quote": TEXT}),
        },
        "title_english": TEXT,
    }
)

VOLTAGE = re.compile(r"(\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)*)\s*(kv|v)(?![a-z])", re.IGNORECASE)
NUMBER = re.compile(r"\d+(?:\.\d+)?")
# A comma between thousands, as in 22,900V.
THOUSANDS = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")


class Flag(StrEnum):
    """Reasons a person should look. Listed in the report in this order."""

    NOT_ENOUGH_INFORMATION = "not enough information to identify in-scope equipment"
    THROUGH_CONTRACTOR = "equipment would be supplied through a works contract (contractor)"
    PART_OR_KIT = "spare part or kit, not complete equipment"
    VOLTAGE_UNCLEAR = "a voltage is written but it is not clear what it describes"
    VOLTAGE_NEEDED = "the equipment is often above the voltage limit, and no voltage is stated"
    BIDDER_RESTRICTION = "the text states a restriction on who may bid"
    UNCHECKED_ANSWER = "an answer's quote is not in the notice and was ignored"


@dataclass(frozen=True)
class Rules:
    """The assessment rules from config/assessment.toml."""

    low_max_kv: float
    medium_max_kv: float
    in_scope: frozenset[str]
    possibly_in_scope: frozenset[str]
    excluded: frozenset[str]
    other: frozenset[str]
    needs_voltage: tuple[str, ...] = ()
    """Equipment names that are GO only with a stated voltage, such as GIS."""
    review_below_days: int | None = None
    """A tender closing in fewer days is REVIEW."""
    firm_service_words: tuple[str, ...] = ()
    """Words that, in a checked service quote, keep a NO-GO even with a product search term."""


EXCLUDED_EQUIPMENT = "all named equipment is outside the product scope"


class Scope(StrEnum):
    """What the checked equipment answers show, for the fit class."""

    IN_SCOPE = "in-scope equipment named"
    POSSIBLY = "possibly in-scope equipment named"
    NONE = "no in-scope equipment named"


def load_rules(path: Path) -> Rules:
    """Read config/assessment.toml and check every category is in one group."""
    try:
        document = tomllib.loads(path.read_text(encoding="utf-8"))
        groups = document["categories"]
        rules = Rules(
            low_max_kv=float(document["voltage"]["low_max_kv"]),
            medium_max_kv=float(document["voltage"]["medium_max_kv"]),
            in_scope=frozenset(groups["in_scope"]),
            possibly_in_scope=frozenset(groups["possibly_in_scope"]),
            excluded=frozenset(groups["excluded"]),
            other=frozenset(groups["other"]),
            needs_voltage=tuple(str(t) for t in document["voltage"].get("needs_voltage", [])),
            firm_service_words=tuple(
                str(w) for w in document.get("guard", {}).get("firm_service_words", [])
            ),
            review_below_days=(
                int(document["lead_time"]["review_below_days"]) if "lead_time" in document else None
            ),
        )
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise ProfileError(f"{path}: cannot read the assessment rules ({error})") from error
    except (KeyError, TypeError, ValueError) as error:
        raise ProfileError(f"{path}: missing or invalid assessment rule ({error!r})") from error
    listed = [rules.in_scope, rules.possibly_in_scope, rules.excluded, rules.other]
    every = [category for group in listed for category in group]
    if sorted(every) != sorted(CATEGORIES):
        raise ProfileError(f"{path}: every category must be listed in exactly one group")
    if not 0 < rules.low_max_kv < rules.medium_max_kv:
        raise ProfileError(f"{path}: voltage limits must satisfy 0 < low_max_kv < medium_max_kv")
    return rules


@dataclass(frozen=True)
class Quoted:
    answer: str
    quote: str


@dataclass(frozen=True)
class Requirement:
    kind: str
    value: str
    """Claude's English wording, checked: every number in it appears in the quote."""
    quote: str


class Outcome(StrEnum):
    ASSESSED = "assessed"
    NOT_ASSESSED = "not assessed"


@dataclass(frozen=True)
class Assessment:
    """Claude's checked answers about one tender, and what the rules make of them."""

    notice: Notice
    outcome: Outcome
    detail: str
    """Why the notice was not assessed, if it was not."""
    equipment: tuple[Quoted, ...] = ()
    item_kind: Quoted | None = None
    purchase: Quoted | None = None
    voltage: Quoted | None = None
    voltage_band: str = ""
    """low, medium, above the limit, mixed, or empty if no equipment voltage is known."""
    requirements: tuple[Requirement, ...] = ()
    not_verified: tuple[str, ...] = ()
    """Answers and requirements left out because their quote or numbers did not check out."""
    scope: Scope = Scope.NONE
    exclusions: tuple[str, ...] = ()
    """Checked reasons that nothing in scope is bought. Empty if none."""
    firm: bool = False
    """The exclusion rests on a quoted word that names a service with no goods, such as
    감리 (supervision): a product search term in the title does not make it REVIEW."""
    flags: tuple[Flag, ...] = ()
    title_english: str = ""
    """Claude's machine translation of the title. Shown labelled; never used as evidence."""


def _in_text(quote: str, text: str) -> bool:
    return quoted_in(quote, text)


def kilovolts(text: str) -> list[float]:
    """Every voltage written in `text`, in kV. NFKC turns the single kV sign into letters."""
    found: list[float] = []
    plain = THOUSANDS.sub("", unicodedata.normalize("NFKC", text))
    for numbers, unit in VOLTAGE.findall(plain):
        scale = 1.0 if unit.lower() == "kv" else 0.001
        found += [float(number) * scale for number in numbers.split("/")]
    return found


def _numbers(text: str) -> set[str]:
    return set(NUMBER.findall(unicodedata.normalize("NFKC", text).replace(",", "")))


def _band(values: Sequence[float], rules: Rules) -> str:
    """Which voltage band the equipment voltages fall in."""
    if not values:
        return ""
    if max(values) <= rules.low_max_kv:
        return "low"
    if min(values) > rules.low_max_kv and max(values) <= rules.medium_max_kv:
        return "medium"
    if min(values) > rules.medium_max_kv:
        return "above the limit"
    return "mixed"


def evaluate(notice: Notice, answer: dict[str, Any], rules: Rules) -> Assessment:
    """Check Claude's answer against the notice and apply the rules. Pure code."""
    text = notice_text(notice)
    not_verified: list[str] = []

    def checked(name: str, given: str, quote: str, quote_optional: tuple[str, ...]) -> Quoted:
        """A given quote must be in the notice; only `quote_optional` answers may have none."""
        if given in quote_optional and not quote.strip():
            return Quoted(given, "")
        if _in_text(quote, text):
            return Quoted(given, quote)
        not_verified.append(f"{name} {given!r}: quote not in the notice: {quote!r}")
        return Quoted("unclear", "")

    # 1. Check every answer's quote against the notice. A failed quote turns the answer into
    #    "unclear" and is listed as not verified; it can only make the result more doubtful.
    equipment = tuple(
        checked("equipment", item["category"], item["quote"], ("unclear",))
        for item in answer["equipment"]
    )
    item_kind = checked(
        "item kind", answer["item_kind"]["answer"], answer["item_kind"]["quote"], ("unclear",)
    )
    purchase = checked(
        "purchase type",
        answer["purchase_type"]["answer"],
        answer["purchase_type"]["quote"],
        ("unclear",),
    )
    voltage = checked(
        "voltage",
        answer["voltage"]["describes"],
        answer["voltage"]["quote"],
        ("none_stated", "unclear"),
    )
    # A voltage quote must contain a voltage, and only a voltage that describes the equipment
    # counts against the scope (not, for example, the substation's voltage).
    if voltage.quote and not kilovolts(voltage.quote):
        not_verified.append(f"voltage quote has no voltage in it: {voltage.quote!r}")
        voltage = Quoted("unclear", "")
    values = tuple(kilovolts(voltage.quote)) if voltage.answer == "equipment" else ()

    # 2. Requirements: the quote must be in the notice, and every number in Claude's English
    #    must be in the quote, so a converted or invented number is rejected.
    requirements = []
    for item in answer["title_requirements"]:
        kind, value, quote = item["kind"], item["value"].strip(), item["quote"]
        if not value or not _in_text(quote, text):
            not_verified.append(f"{kind} {value!r}: quote not in the notice: {quote!r}")
        elif not _numbers(value) <= _numbers(quote):
            not_verified.append(f"{kind} {value!r}: has numbers that are not in {quote!r}")
        else:
            requirements.append(Requirement(kind, value, quote))

    # 3. Scope, from the checked equipment categories (config/assessment.toml).
    categories = [item.answer for item in equipment]
    is_part = item_kind.answer == "part_or_kit"
    if any(c in rules.in_scope for c in categories):
        scope = Scope.IN_SCOPE
    elif any(c in rules.possibly_in_scope for c in categories):
        scope = Scope.POSSIBLY
    else:
        scope = Scope.NONE

    # 4. Exclusions: checked reasons that nothing in scope is bought. They lead to NO-GO.
    exclusions = []
    if categories and all(c in rules.excluded for c in categories):
        exclusions.append(EXCLUDED_EQUIPMENT)
    # A works contract called a service is a contradiction, not proof that nothing is bought:
    # it must not exclude the tender (found on runs/pcc-dataset-20261130, 2026-11-30).
    service = item_kind.answer == "service" and purchase.answer not in WORKS
    firm = False
    if purchase.answer == "service_only" or service:
        quotes = (purchase.quote, item_kind.quote)
        words = [w for w in rules.firm_service_words if any(w in q for q in quotes)]
        firm = bool(words)
        exclusions.append(
            f"a service only; no goods are bought (`{words[0]}`)"
            if words
            else "a service only; no goods are bought"
        )
    if values and min(values) > rules.medium_max_kv:
        exclusions.append(f"equipment voltage above {rules.medium_max_kv:g} kV")

    # 5. Flags: doubts a person should look at. They lead to REVIEW.
    flags = []
    if not any(c in rules.in_scope for c in categories):
        flags.append(Flag.NOT_ENOUGH_INFORMATION)
    if purchase.answer in WORKS:
        flags.append(Flag.THROUGH_CONTRACTOR)
    if is_part:
        flags.append(Flag.PART_OR_KIT)
    if voltage.answer == "unclear" or _band(values, rules) == "mixed":
        flags.append(Flag.VOLTAGE_UNCLEAR)
    if not values and any(found(term, text) for term in rules.needs_voltage):
        flags.append(Flag.VOLTAGE_NEEDED)
    if any(r.kind == "bidder_limit" for r in requirements):
        flags.append(Flag.BIDDER_RESTRICTION)
    if not_verified:
        flags.append(Flag.UNCHECKED_ANSWER)

    return Assessment(
        notice=notice,
        outcome=Outcome.ASSESSED,
        detail="",
        equipment=equipment,
        item_kind=item_kind,
        purchase=purchase,
        voltage=voltage,
        voltage_band=_band(values, rules),
        requirements=tuple(requirements),
        not_verified=tuple(not_verified),
        scope=scope,
        exclusions=tuple(exclusions),
        firm=firm,
        flags=tuple(flags),
        title_english=str(answer.get("title_english") or "").strip(),
    )


def _message(notice: Notice) -> str:
    data = {"buyer": notice.buyer[0].value, "text": notice_text(notice)}
    return "Tender data:\n" + json.dumps(data, ensure_ascii=False)


def assess(
    notices: Sequence[Notice], claude: Claude | None, instructions: Instructions, rules: Rules
) -> tuple[Assessment, ...]:
    """One request per notice, in the given order."""
    results = []
    for number, notice in enumerate(notices, start=1):
        if claude is None:
            results.append(Assessment(notice, Outcome.NOT_ASSESSED, "no API key was set"))
            continue
        reply = claude.ask(f"assessment {number}", instructions.text, _message(notice), SCHEMA)
        if reply.status is not Status.OK:
            results.append(
                Assessment(notice, Outcome.NOT_ASSESSED, f"{reply.status}: {reply.detail}")
            )
            continue
        try:
            results.append(evaluate(notice, reply.answer, rules))
        except (KeyError, TypeError, AttributeError) as error:
            results.append(
                Assessment(notice, Outcome.NOT_ASSESSED, f"reply has a missing field: {error!r}")
            )
    return tuple(results)
