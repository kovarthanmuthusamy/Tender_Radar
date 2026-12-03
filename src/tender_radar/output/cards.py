"""One card per tender (or per group of lots) in the Markdown report, and the REVIEW groups.

A card leads with Claude's English title, marked "MT" (machine translation, not evidence), and
the original title under it. Then one line each: buyer and fit, closing date with the source's
own text, why not GO, the reasoning with its quotes, the requirements found, what is not in
source, the documents listed, the links, the ID and the trace to the saved file.

Wording shared by many cards (what "MT" means, KEPCO's registration note, the fit classes) is
printed once in the report and referred to from the card. Each card has a number, such as G1
or R4, that the report's summary tables use.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from tender_radar.assess.assessment import REQUIREMENT_KINDS, Flag, Outcome
from tender_radar.assess.requirements import EXTRA, FIELDS, Extracted, full_text
from tender_radar.collect.documents import Access, DocumentStatus
from tender_radar.core.notice import Notice
from tender_radar.decide.decision import ENGLISH, Decision, Fit, Result, english, reasoning
from tender_radar.output.format import NOT_IN_SOURCE, cell, code, link, tender_id, trace
from tender_radar.output.lots import lots

# A tender closing within this many days of the source's run day is marked in the report.
SOON_DAYS = 3
SOON = "⚠"


def no_equipment_named(d: Decision) -> bool:
    """Fit 1: no in-scope or possibly in-scope equipment was found in the text.

    A tender kept in REVIEW by a product search term has fit 2 and stays with the real doubts.
    """
    return d.fit is Fit.WEAK


NO_EQUIPMENT_GROUP = "No in-scope equipment named"


# Shown in this order. A tender goes in the first group it belongs to, except that one with
# no in-scope equipment named always goes in the last group, so real doubts come first.
REVIEW_GROUPS: tuple[tuple[str, Callable[[Decision], bool]], ...] = (
    ("Not assessed by Claude", lambda d: d.assessment.outcome is Outcome.NOT_ASSESSED),
    (
        "Supplied through a contractor",
        lambda d: Flag.THROUGH_CONTRACTOR in d.assessment.flags and not no_equipment_named(d),
    ),
    (
        "Spare parts and kits",
        lambda d: Flag.PART_OR_KIT in d.assessment.flags and not no_equipment_named(d),
    ),
    ("Other doubts", lambda d: not no_equipment_named(d)),
    (NO_EQUIPMENT_GROUP, no_equipment_named),
)


def review_group(decision: Decision) -> str | None:
    if decision.result is not Result.REVIEW:
        return None
    return next(title for title, belongs in REVIEW_GROUPS if belongs(decision))


@dataclass(frozen=True)
class Entry:
    """One card: a single tender, or the lots of one buy, with its number in the report."""

    number: str
    tenders: Sequence[Decision]

    @property
    def first(self) -> Decision:
        return self.tenders[0]


def entries(decisions: Sequence[Decision], prefix: str, start: int = 1) -> list[Entry]:
    """The cards for these decisions in their order, lots of one buy on one card, numbered
    from `start` with `prefix` (G for GO, R for REVIEW)."""
    return [Entry(f"{prefix}{start + n}", group) for n, group in enumerate(lots(decisions))]


def soon(decision: Decision) -> bool:
    return decision.days_left is not None and decision.days_left <= SOON_DAYS


def translated(decision: Decision) -> bool:
    """Whether Claude's English title differs from the original, so it is worth showing."""
    a = decision.assessment
    original = " ".join(a.notice.title[0].value.split()).casefold()
    return bool(a.title_english) and " ".join(a.title_english.split()).casefold() != original


def english_title(decision: Decision) -> str:
    """Claude's English title, marked MT; the original title if there is none or it is the
    same, as on an English-language source."""
    a = decision.assessment
    if translated(decision) and a.title_english:
        return f"{code(a.title_english)} ({ENGLISH})"
    return code(a.notice.title[0].value)


def closing_day(notice: Notice) -> str:
    """The closing day as read from the source, written the same way for every source."""
    return notice.closes.day.isoformat() if notice.closes else NOT_IN_SOURCE


def days_left(decision: Decision) -> str:
    if decision.days_left is None:
        return "unknown"
    return f"{decision.days_left} {SOON}" if soon(decision) else str(decision.days_left)


def summary_row(entry: Entry, labels: Mapping[Notice, str], with_reasons: bool) -> str:
    """One table row for a card: number, closing day, days left, title, buyer (and reasons)."""
    d = entry.first
    notice = d.assessment.notice
    title = english_title(d)
    if len(entry.tenders) > 1:
        title += f" and {len(entry.tenders) - 1} more lots"
    new = sum(labels.get(t.assessment.notice) == "new" for t in entry.tenders)
    number = entry.number + (" new" if new else "")
    row = [number, closing_day(notice), days_left(d), title, code(notice.buyer[0].value)]
    if with_reasons:
        row.append("; ".join(d.reasons))
    return "| " + " | ".join(cell(value) for value in row) + " |"


def _requirement_lines(
    decision: Decision, has_text: bool, status: DocumentStatus | None
) -> list[str]:
    """The title requirements found, then one line naming everything not in source."""
    found = {r.kind: r for r in decision.assessment.requirements}
    where = "title and notice text" if has_text else "title"
    shown = [
        f"{kind.replace('_', ' ').capitalize()} {code(found[kind].quote)} "
        f"({english(found[kind].value)})"
        for kind in REQUIREMENT_KINDS
        if kind in found
    ]
    missing = [kind.replace("_", " ") for kind in REQUIREMENT_KINDS if kind not in found]
    lines = [f"- **Requirements found ({where}):** " + ("; ".join(shown) or "none")]
    if status and status.access is Access.FULL_DOCUMENTS:
        technical = "technical requirements: documents reached"
    elif has_text:
        technical = "technical requirements: documents not reached; see the notice text below"
    else:
        technical = (
            "technical requirements (ratings, standards, certificates, delivery terms): "
            "documents not reached"
        )
    lines.append(f"- **{NOT_IN_SOURCE.capitalize()}:** " + ", ".join([*missing, technical]))
    return lines


def _text_requirements(found: Extracted | None) -> list[str]:
    """Card lines for requirements found in a tender's full text."""
    if found is None or found.status == "no text beyond the title":
        return []
    lines = ["- **Key requirements from the notice text:**"]
    if found.status != "extracted":
        return [*lines, f"  - {found.status}"]
    by_field: dict[str, list[str]] = {}
    for item in found.items:
        by_field.setdefault(item.field, []).append(f"{code(item.quote)} ({english(item.value)})")
    for name in FIELDS:
        if name in by_field:
            lines.append(f"  - {name.replace('_', ' ').capitalize()}: " + "; ".join(by_field[name]))
    missing = [name.replace("_", " ") for name in FIELDS if name not in by_field]
    if missing:
        lines.append(f"  - {NOT_IN_SOURCE.capitalize()}: " + ", ".join(missing))
    # Facts outside the fields above: listed only when Claude found some.
    if EXTRA in by_field:
        lines.append("  - Other information found:")
        lines += [f"    - {row}" for row in by_field[EXTRA]]
    if found.truncated:
        lines.append("  - Note: the text was too long and only its start was read")
    if found.not_verified:
        lines.append(f"  - Not verified, ignored: {len(found.not_verified)}; see the JSON")
    return lines


def _closes_line(decision: Decision) -> str:
    notice = decision.assessment.notice
    if notice.closes is None:
        return f"- **Closes:** {NOT_IN_SOURCE}"
    c = notice.closes
    left = ""
    if decision.days_left is not None:
        left = f", {decision.days_left} days left" + (f" {SOON}" if soon(decision) else "")
    time = f"time {c.time.strftime('%H:%M')}" if c.time else "no time given"
    return f"- **Closes:** {closing_day(notice)}{left} (source: {c.field} {code(c.value)}, {time})"


def _buyer_line(decision: Decision, labels: Mapping[Notice, str], lots_new: str = "") -> str:
    notice = decision.assessment.notice
    fit = decision.fit
    label = lots_new or labels.get(notice, "")
    return (
        f"- **Buyer:** {code(notice.buyer[0].value)} · **Fit:** {int(fit)}, "
        f"{fit.label.split(':')[0]}" + (f" · {label}" if label else "")
    )


def _eligibility_line(decision: Decision, notes: Mapping[str, int]) -> list[str]:
    numbers = [str(notes[n]) for n in decision.eligibility if n in notes]
    if not numbers:
        return []
    return [
        f"- **Eligibility:** see note {', '.join(numbers)} under Notes (a note, not a decision)"
    ]


def _documents_line(status: DocumentStatus | None) -> list[str]:
    if status is None:
        return ["- **Documents:** status not checked"]
    if status.access is Access.FULL_DOCUMENTS:
        return [f"- **Documents:** reached ({status.portal or 'portal unknown'})"]
    names = ", ".join(code(x.name) for x in status.documents) or "none listed"
    why = f"{status.why} ({status.detail})" if status.why else status.detail
    return [f"- **Documents listed:** {names}. **Not opened:** {why}"]


def _links_line(notice: Notice, status: DocumentStatus | None) -> str:
    page = status.source_page if status else None
    parts = [
        f"source {link(page or notice.link.url)}"
        + ("" if page else " (list page; no page for this tender)")
    ]
    if status and status.notice_url:
        parts.append(f"buyer's notice (not opened by the agent) {link(status.notice_url)}")
    return "- **Links:** " + " · ".join(parts)


def _heading(entry: Entry) -> list[str]:
    d = entry.first
    lot = f" · {len(entry.tenders)} lots" if len(entry.tenders) > 1 else ""
    more = " and others" if len(entry.tenders) > 1 else ""
    original = code(d.assessment.notice.title[0].value)
    lines = [f"#### {entry.number}{lot} · {english_title(d)}{more}", ""]
    if translated(d):
        lines += [original + more, ""]
    return lines


def _posted(notice: Notice, labels: Mapping[Notice, str]) -> str:
    """The posting date as the source gives it, marked if the tender is new."""
    day = notice.posted.day.isoformat() if notice.posted else "not in source"
    return f"{day}, new" if labels.get(notice) == "new" else day


def _lotcard(
    entry: Entry,
    documents: Mapping[Notice, DocumentStatus],
    sources: Mapping[str, Mapping[str, Any]],
    labels: Mapping[Notice, str],
    notes: Mapping[str, int],
) -> list[str]:
    """One card for lots of one buy. Every lot keeps its own ID, title and source link."""
    group, first = entry.tenders, entry.first
    notice = first.assessment.notice
    new = sum(labels.get(d.assessment.notice) == "new" for d in group)
    lines = _heading(entry)
    lines.append(_buyer_line(first, labels, lots_new=f"new: {new} of {len(group)}"))
    lines.append(_closes_line(first))
    if first.reasons:
        lines.append("- **Why not GO (every lot):** " + "; ".join(first.reasons))
    lines.append(f"- **Reasoning, first lot:** {first.reasoning}")
    lines += _eligibility_line(first, notes)
    lines += [
        line.replace("**Documents listed:**", "**First lot's documents listed:**", 1)
        for line in _documents_line(documents.get(notice))
    ]
    lines.append(
        "- **Grouped by the report:** the same buyer, closing date, result and reasons, and the "
        "same title apart from the reference code, model and quantity. Each lot is a separate "
        "tender; approve each by its own ID. Each lot's full assessment and documents are in "
        "the JSON report."
    )
    lines += ["", "| ID for approval | Title | Posted | Source |", "|---|---|---|---|"]
    for d in group:
        n = d.assessment.notice
        status = documents.get(n)
        page = status.source_page if status else None
        row = [
            f"`{tender_id(n)}`",
            code(n.title[0].value),
            _posted(n, labels),
            link(page or n.link.url),
        ]
        lines.append("| " + " | ".join(cell(value) for value in row) + " |")
    lines += ["", f"- **Trace, first lot:** {trace(notice, sources)}", ""]
    return lines


def cards(
    selected: Sequence[Entry],
    documents: Mapping[Notice, DocumentStatus],
    sources: Mapping[str, Mapping[str, Any]],
    extracted: Mapping[Notice, Extracted],
    labels: Mapping[Notice, str],
    notes: Mapping[str, int] | None = None,
) -> list[str]:
    """The cards for these entries, lots of one buy on one card."""
    lines: list[str] = []
    for entry in selected:
        if len(entry.tenders) == 1:
            lines += card(entry, documents, sources, extracted, labels, notes or {})
        else:
            lines += _lotcard(entry, documents, sources, labels, notes or {})
    return lines


def card(
    entry: Entry,
    documents: Mapping[Notice, DocumentStatus],
    sources: Mapping[str, Mapping[str, Any]],
    extracted: Mapping[Notice, Extracted],
    labels: Mapping[Notice, str] | None = None,
    notes: Mapping[str, int] | None = None,
) -> list[str]:
    """The card for one tender."""
    decision = entry.first
    a, notice = decision.assessment, decision.assessment.notice
    status = documents.get(notice)
    has_text = bool(full_text(notice))
    lines = _heading(entry)
    lines.append(_buyer_line(decision, labels or {}))
    lines.append(_closes_line(decision))
    if decision.reasons:
        lines.append("- **Why not GO:** " + "; ".join(decision.reasons))
    lines.append(f"- **Reasoning:** {reasoning(a, with_requirements=False)}")
    # A tender Claude could not assess was not read: nothing is "not in source".
    if a.outcome is not Outcome.NOT_ASSESSED:
        lines += _requirement_lines(decision, has_text, status)
    lines += _text_requirements(extracted.get(notice))
    if a.not_verified:
        lines.append(f"- **Not verified, ignored:** {len(a.not_verified)} answer(s); see the JSON")
    lines += _eligibility_line(decision, notes or {})
    lines += _documents_line(status)
    lines.append(_links_line(notice, status))
    lines.append(
        f"- **ID for approval:** `{tender_id(notice)}` · **Trace:** {trace(notice, sources)}"
    )
    lines.append("")
    return lines
