"""One card per tender (or per group of lots) in the Markdown report, and the REVIEW groups.

A card shows where every fact came from: the tender text in code spans, Claude's English
labelled as not evidence, "not in source" for anything the source does not state, and a
trace to the saved file and its SHA-256.
"""

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from tender_radar.assess.assessment import REQUIREMENT_KINDS, Flag, Outcome
from tender_radar.assess.requirements import EXTRA, FIELDS, Extracted, full_text
from tender_radar.collect.documents import Access, DocumentStatus
from tender_radar.core.notice import Notice
from tender_radar.decide.decision import Decision, Fit, Result, english
from tender_radar.output.format import NOT_IN_SOURCE, TECHNICAL, code, link, tender_id, trace
from tender_radar.output.lots import lots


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


def requirements(decision: Decision) -> list[tuple[str, str]]:
    """The title requirements as (label, value) rows; missing ones say not in source."""
    found = {r.kind: r for r in decision.assessment.requirements}
    rows = []
    for kind in REQUIREMENT_KINDS:
        item = found.get(kind)
        label = kind.replace("_", " ").capitalize()
        rows.append(
            (label, f"{code(item.quote)} ({english(item.value)})" if item else NOT_IN_SOURCE)
        )
    return rows


def _text_requirements(found: Extracted | None) -> list[str]:
    """Card lines for requirements found in a tender's full text."""
    if found is None or found.status == "no text beyond the title":
        return []
    lines = ["- Key requirements from the notice text:"]
    if found.status != "extracted":
        return [*lines, f"  - {found.status}"]
    by_field: dict[str, list[str]] = {}
    for item in found.items:
        by_field.setdefault(item.field, []).append(f"{code(item.quote)} ({english(item.value)})")
    for name in FIELDS:
        label = name.replace("_", " ").capitalize()
        shown = "; ".join(by_field[name]) if name in by_field else NOT_IN_SOURCE
        lines.append(f"  - {label}: {shown}")
    # Facts outside the fields above: listed only when Claude found some.
    if EXTRA in by_field:
        lines.append("  - Other information found:")
        lines += [f"    - {row}" for row in by_field[EXTRA]]
    if found.truncated:
        lines.append("  - Note: the text was too long and only its start was read")
    if found.not_verified:
        lines.append(f"  - Not verified, ignored: {len(found.not_verified)}; see the JSON")
    return lines


def _marker(notice: Notice, labels: Mapping[Notice, str]) -> str:
    label = labels.get(notice)
    return f" · {label}" if label else ""


def _lotcard(
    group: Sequence[Decision],
    documents: Mapping[Notice, DocumentStatus],
    sources: Mapping[str, Mapping[str, Any]],
    labels: Mapping[Notice, str],
) -> list[str]:
    """One card for lots of one buy. Every lot keeps its own ID, title and source link."""
    first = group[0]
    notice = first.assessment.notice
    closes = code(notice.closes.value) if notice.closes else NOT_IN_SOURCE
    new = sum(labels.get(d.assessment.notice) == "new" for d in group)
    lines = [
        f"#### {first.result} · fit {int(first.fit)} · {len(group)} lots · "
        f"{code(notice.title[0].value)} and others",
        "",
        "- Grouped by the report: the same buyer, closing date, result and reasons, and the "
        "same title apart from the reference code, model and quantity. Each lot is a separate "
        "tender; approve each by its own ID. Each lot's full assessment is in the JSON report.",
        f"- New: {new} of {len(group)}",
        f"- Buyer: {code(notice.buyer[0].value)}",
        f"- Closes, as listed by the source (not the buyer's own notice): {closes}",
    ]
    if first.days_left is not None:
        lines.append(f"- Days left: {first.days_left}, counted from the source's run day")
    lines += [f"- Eligibility (a note, not a decision): {note}" for note in first.eligibility]
    if first.reasons:
        lines.append("- Why not GO (every lot): " + "; ".join(first.reasons))
    lines.append(f"- Fit: {int(first.fit)}, {first.fit.label}")
    lines.append(f"- Reasoning, first lot: {first.reasoning}")
    lines += ["", "| ID for approval | Title | New | Source |", "|---|---|---|---|"]
    for d in group:
        n = d.assessment.notice
        status = documents.get(n)
        page = status.source_page if status else None
        label = labels.get(n, "")
        lines.append(
            f"| `{tender_id(n)}` | {code(n.title[0].value).replace('|', '\\|')} | {label} | "
            f"{link(page or n.link.url)} |"
        )
    lines += ["", f"- Trace, first lot: {trace(notice, sources)}", ""]
    return lines


def cards(
    decisions: Sequence[Decision],
    documents: Mapping[Notice, DocumentStatus],
    sources: Mapping[str, Mapping[str, Any]],
    extracted: Mapping[Notice, Extracted],
    labels: Mapping[Notice, str],
) -> list[str]:
    """Cards for these decisions, with lots of one buy on one card."""
    lines: list[str] = []
    for group in lots(decisions):
        if len(group) == 1:
            lines += card(group[0], documents, sources, extracted, labels)
        else:
            lines += _lotcard(group, documents, sources, labels)
    return lines


def card(
    decision: Decision,
    documents: Mapping[Notice, DocumentStatus],
    sources: Mapping[str, Mapping[str, Any]],
    extracted: Mapping[Notice, Extracted],
    labels: Mapping[Notice, str] | None = None,
) -> list[str]:
    """The card for one tender."""
    a, notice = decision.assessment, decision.assessment.notice
    status = documents.get(notice)
    closes = (
        f"{code(notice.closes.value)} ({notice.closes.field}, time "
        f"{notice.closes.time.isoformat() if notice.closes.time else 'not given'})"
        if notice.closes
        else NOT_IN_SOURCE
    )
    lines = [
        f"#### {decision.result} · fit {int(decision.fit)}{_marker(notice, labels or {})} · "
        f"{code(notice.title[0].value)}",
        "",
        f"- ID for approval: `{tender_id(notice)}`",
        f"- English (machine translation by Claude, not evidence): "
        f"{code(a.title_english) if a.title_english else 'not available'}",
        f"- Buyer: {code(notice.buyer[0].value)}",
        f"- Closes, as listed by the source (not the buyer's own notice): {closes}",
    ]
    if decision.days_left is not None:
        lines.append(f"- Days left: {decision.days_left}, counted from the source's run day")
    lines += [f"- Eligibility (a note, not a decision): {note}" for note in decision.eligibility]
    if decision.reasons:
        lines.append("- Why not GO: " + "; ".join(decision.reasons))
    lines.append(f"- Fit: {int(decision.fit)}, {decision.fit.label}")
    lines.append(f"- Reasoning: {decision.reasoning}")
    # Claude's assessment reads the title and, when the source gives one, the notice text.
    has_text = bool(full_text(notice))
    lines.append(
        "- Key requirements from the title and notice text:"
        if has_text
        else "- Key requirements from the title:"
    )
    lines += [f"  - {label}: {value}" for label, value in requirements(decision)]
    if status and status.access is Access.FULL_DOCUMENTS:
        access = "documents reached"
    elif has_text:
        access = "documents not reached; see the requirements from the notice text below"
    else:
        access = f"{NOT_IN_SOURCE}; documents not reached"
    lines.append(f"  - {TECHNICAL}: {access}")
    lines += _text_requirements(extracted.get(notice))
    if a.not_verified:
        lines.append(f"- Not verified, ignored: {len(a.not_verified)} answer(s); see the JSON")
    page = status.source_page if status else None
    lines.append(
        f"- Source: {link(page or notice.link.url)}"
        + ("" if page else " (list page; no page for this tender)")
    )
    if status and status.notice_url:
        lines.append(f"- Buyer's notice (not opened by the agent): {link(status.notice_url)}")
    lines.append(f"- Trace: {trace(notice, sources)}")
    lines.append("")
    return lines
