"""The account manager's report, as Markdown, and the same content as JSON.

Nothing reaches a buyer from here: the report only lists tenders for a person to approve.
Every fact shown is copied from the source or checked against it; Claude's English is
labelled. Text from tenders is shown in code spans, so it cannot add links or formatting.
"""

import datetime as dt
import hashlib
import json
import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from tender_radar.assessment import REQUIREMENT_KINDS, Flag, Outcome
from tender_radar.decision import ENGLISH, Decision, Fit, Result, ordered
from tender_radar.documents import Access, DocumentStatus
from tender_radar.notice import Notice
from tender_radar.requirements import FIELDS, Extracted
from tender_radar.screening import ScreeningRun, Verdict

NOT_IN_SOURCE = "not in source"
TECHNICAL = "Technical requirements (ratings, standards, certificates, delivery terms)"
APPROVAL = (
    "**Approval required.** No buyer may be contacted about any tender in this report until "
    "a person has approved it."
)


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


@dataclass(frozen=True)
class RunFacts:
    """Everything about the run that is not a tender."""

    run_at: str
    selection: str
    """Which selection method chose these tenders."""
    sources: Sequence[Mapping[str, Any]]
    """The `sources` blocks of selection.json."""
    failed_sources: Sequence[Mapping[str, Any]] = ()
    model: str = ""
    requests: int = 0
    cost_usd: float = 0.0
    claude_stopped: str | None = None
    instructions: Mapping[str, str] = field(default_factory=dict)
    """Instruction file name to version."""
    open_not_selected: int = 0
    notes: Sequence[str] = ()
    """Caveats about a source read in this run, shown in the Run section."""


def code(text: str) -> str:
    """Tender text as an inline code span: no Markdown inside it is read."""
    clean = " ".join(str(text).split()).replace("`", "'")
    return f"`{clean}`" if clean else "`(empty)`"


def link(url: str | None) -> str:
    """A clickable link only for a well-formed http(s) address; otherwise plain text.

    ALIO gives some buyer addresses without a scheme; those get https only if they start
    with a host name, so text such as "javascript:..." never becomes a link.
    """
    if not url:
        return "none"
    if set(url) & set(" <>`\n\"'"):
        return code(url)
    full = url
    if "://" not in url:
        if not re.match(r"^[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+(/|$)", url):
            return code(url)
        full = "https://" + url
    parts = urlsplit(full)
    if parts.scheme in ("http", "https") and parts.hostname and "." in parts.hostname:
        return f"<{full}>"
    return code(url)


def _trace(notice: Notice, sources: Mapping[str, Mapping[str, Any]]) -> str:
    source = sources.get(notice.source_id, {})
    places = ", ".join(str(p) for p in notice.positions)
    return (
        f"{notice.source_id} record {places} in `{source.get('saved_file', '?')}` "
        f"(SHA-256 {str(source.get('sha256', '?'))[:16]}…)"
    )


def review_group(decision: Decision) -> str | None:
    if decision.result is not Result.REVIEW:
        return None
    return next(title for title, belongs in REVIEW_GROUPS if belongs(decision))


def tender_id(notice: Notice) -> str:
    """The same from day to day while the tender's title, buyer and closing date stay the same.
    Row numbers move between days, and reference codes repeat across lots, so neither is used.
    """
    parts = [notice.title[0].value, notice.buyer[0].value if notice.buyer else ""]
    parts.append(notice.closes.value if notice.closes else "")
    text = "\n".join(unicodedata.normalize("NFKC", part).strip() for part in parts)
    return f"{notice.source_id}-{hashlib.sha256(text.encode()).hexdigest()[:10]}"


def _requirements(decision: Decision) -> list[tuple[str, str]]:
    found = {r.kind: r for r in decision.assessment.requirements}
    rows = []
    for kind in REQUIREMENT_KINDS:
        item = found.get(kind)
        label = kind.replace("_", " ").capitalize()
        rows.append(
            (label, f"{code(item.quote)} ({ENGLISH}: {item.value})" if item else NOT_IN_SOURCE)
        )
    return rows


def _tender_json(
    decision: Decision,
    documents: Mapping[Notice, DocumentStatus],
    sources: Mapping[str, Mapping[str, Any]],
    extracted: Mapping[Notice, Extracted],
) -> dict[str, Any]:
    a, notice = decision.assessment, decision.assessment.notice
    status = documents.get(notice)
    found = extracted.get(notice)
    return {
        "id": tender_id(notice),
        "result": decision.result,
        "review_group": review_group(decision),
        "fit": int(decision.fit),
        "fit_label": decision.fit.label,
        "days_left": decision.days_left,
        "eligibility": list(decision.eligibility),
        "reasons": list(decision.reasons),
        "reasoning": decision.reasoning,
        "title": [
            {"field": t.field, "language": t.language, "value": t.value} for t in notice.title
        ],
        "title_english_machine_translation": a.title_english,
        "buyer": [{"field": b.field, "value": b.value} for b in notice.buyer],
        "closes": None
        if notice.closes is None
        else {"field": notice.closes.field, "value": notice.closes.value},
        "requirements": [
            {"kind": r.kind, "value_english_by_claude": r.value, "quote": r.quote}
            for r in a.requirements
        ],
        "not_verified": list(a.not_verified),
        "text_requirements": None
        if found is None
        else {
            "status": found.status,
            "truncated": found.truncated,
            "items": [
                {"field": i.field, "value_english_by_claude": i.value, "quote": i.quote}
                for i in found.items
            ],
            "not_verified": list(found.not_verified),
        },
        "documents": None
        if status is None
        else {
            "access": status.access,
            "why": status.why,
            "detail": status.detail,
            "portal": status.portal,
            "notice_url": status.notice_url,
            "source_page": status.source_page,
            "listed": [{"name": d.name, "url": d.url} for d in status.documents],
        },
        "source_list_link": notice.link.url,
        "trace": _trace(notice, sources),
    }


def _text_requirements(found: Extracted | None) -> list[str]:
    if found is None or found.status == "no text beyond the title":
        return []
    lines = ["- Key requirements from the notice text:"]
    if found.status != "extracted":
        return [*lines, f"  - {found.status}"]
    by_field: dict[str, list[str]] = {}
    for item in found.items:
        by_field.setdefault(item.field, []).append(f"{code(item.quote)} ({ENGLISH}: {item.value})")
    for name in FIELDS:
        label = name.replace("_", " ").capitalize()
        shown = "; ".join(by_field[name]) if name in by_field else NOT_IN_SOURCE
        lines.append(f"  - {label}: {shown}")
    if found.truncated:
        lines.append("  - Note: the text was too long and only its start was read")
    if found.not_verified:
        lines.append(f"  - Not verified, ignored: {len(found.not_verified)}; see the JSON")
    return lines


def _card(
    decision: Decision,
    documents: Mapping[Notice, DocumentStatus],
    sources: Mapping[str, Mapping[str, Any]],
    extracted: Mapping[Notice, Extracted],
) -> list[str]:
    a, notice = decision.assessment, decision.assessment.notice
    status = documents.get(notice)
    closes = (
        f"{code(notice.closes.value)} ({notice.closes.field}, time "
        f"{notice.closes.time.isoformat() if notice.closes.time else 'not given'})"
        if notice.closes
        else NOT_IN_SOURCE
    )
    lines = [
        f"#### {decision.result} · fit {int(decision.fit)} · {code(notice.title[0].value)}",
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
    lines.append("- Key requirements from the title:")
    lines += [f"  - {label}: {value}" for label, value in _requirements(decision)]
    access = (
        "documents reached"
        if status and status.access is Access.FULL_DOCUMENTS
        else f"{NOT_IN_SOURCE}; documents not reached"
    )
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
    lines.append(f"- Trace: {_trace(notice, sources)}")
    lines.append("")
    return lines


def build(
    facts: RunFacts,
    decisions: Sequence[Decision],
    documents: Mapping[Notice, DocumentStatus],
    screening: ScreeningRun | None = None,
    extracted: Mapping[Notice, Extracted] | None = None,
) -> tuple[str, dict[str, Any]]:
    extracted = extracted or {}
    sources = {str(s["id"]): s for s in facts.sources}
    decisions = ordered(decisions)
    counts = Counter(d.result for d in decisions)
    selected = [d for d in decisions if d.result is not Result.NO_GO]
    reached = [
        d
        for d in selected
        if (s := documents.get(d.assessment.notice)) and s.access is Access.FULL_DOCUMENTS
    ]
    why = Counter(
        str(s.why) if (s := documents.get(d.assessment.notice)) else "document status not checked"
        for d in selected
        if d not in reached
    )
    not_screened = (
        [s for s in screening.results if s.verdict is Verdict.NOT_SCREENED] if screening else []
    )

    md = [
        "# Tender radar report",
        "",
        APPROVAL,
        "",
        "## Run",
        "",
        f"- Run at: {facts.run_at}",
        f"- Selection: {facts.selection}",
        "- Sources read: "
        + (", ".join(f"{s['country']} ({s['id']})" for s in facts.sources) or "none"),
    ]
    if facts.failed_sources:
        md.append(
            "- **Sources not read:** "
            + "; ".join(f"{s['country']} ({s['id']}): {s['reason']}" for s in facts.failed_sources)
            + ". Their tenders are missing from this report."
        )
    md += [
        f"- Model: {facts.model or 'none'}; requests {facts.requests}; "
        f"estimated cost ${facts.cost_usd:.2f}",
        "- Instructions: "
        + (", ".join(f"{k} {v}" for k, v in facts.instructions.items()) or "none"),
    ]
    if facts.claude_stopped:
        md.append(f"- **Claude stopped early:** {facts.claude_stopped}")
    md += [
        f"- Results: GO {counts[Result.GO]}, REVIEW {counts[Result.REVIEW]}, "
        f"NO-GO {counts[Result.NO_GO]}",
        f"- Open tenders not selected: {facts.open_not_selected}",
        *(f"- **Note:** {note}" for note in facts.notes),
        "",
        "## Document coverage",
        "",
        f"Of {len(selected)} GO and REVIEW tenders, **{len(reached)} had full documents** and "
        f"**{len(selected) - len(reached)} had titles only**.",
        "",
    ]
    md += [f"- {reason}: {n}" for reason, n in sorted(why.items())]
    md += ["", f"## GO ({counts[Result.GO]})", ""]
    for d in decisions:
        if d.result is Result.GO:
            md += _card(d, documents, sources, extracted)
    md += [f"## REVIEW ({counts[Result.REVIEW]})", ""]
    for title, _ in REVIEW_GROUPS:
        group = [d for d in decisions if review_group(d) == title]
        if not group:
            continue
        md += [f"### {title} ({len(group)})", ""]
        if title == NO_EQUIPMENT_GROUP:
            md += [
                "Claude found no in-scope or possibly in-scope equipment in these titles. They "
                "are REVIEW, not NO-GO, because that is not proof nothing in scope is bought.",
                "",
            ]
        for d in group:
            md += _card(d, documents, sources, extracted)
    md += [
        f"## NO-GO ({counts[Result.NO_GO]})",
        "",
        "Decided by the agent alone: each has a checked reason that nothing in scope is bought.",
        "",
        "| Title | Buyer | Closes | Reason |",
        "|---|---|---|---|",
    ]
    for d in decisions:
        if d.result is Result.NO_GO:
            n = d.assessment.notice
            closes = code(n.closes.value) if n.closes else NOT_IN_SOURCE
            md.append(
                f"| {code(n.title[0].value)} | {code(n.buyer[0].value)} | {closes} | "
                f"{'; '.join(d.reasons)} |"
            )
    md += [
        "",
        "## Requirements not available",
        "",
        "Tenders whose documents the agent could not reach. Every requirement not in the "
        'title is marked "not in source". The account manager can open these by hand.',
        "",
        "| Title | Portal | Why | Documents listed (not opened) | Links |",
        "|---|---|---|---|---|",
    ]
    for d in selected:
        if d in reached:
            continue
        status = documents.get(d.assessment.notice)
        names = ", ".join(code(x.name) for x in status.documents) if status else ""
        links = (
            ", ".join(link(u) for u in (status.source_page, status.notice_url) if u)
            if status
            else ""
        )
        detail = f"{status.why}: {status.detail}" if status else "document status not checked"
        md.append(
            f"| {code(d.assessment.notice.title[0].value)} | "
            f"{(status.portal if status else None) or 'unknown'} | {detail} | "
            f"{names or 'none'} | {links or 'none'} |"
        )
    md += ["", "## Problems", ""]
    md.append(f"- Not screened by Claude: {len(not_screened)}")
    md += [f"  - {code(s.notice.title[0].value)}: {s.note}" for s in not_screened]
    not_assessed = [d for d in decisions if d.assessment.outcome is Outcome.NOT_ASSESSED]
    md.append(f"- Not assessed by Claude: {len(not_assessed)} (listed under REVIEW)")
    md += ["", "## Sources", ""]
    md += [f"- {s['country']}: {s['attribution']}" for s in facts.sources]
    md += ["", APPROVAL, ""]

    data = {
        "approval_required": True,
        "run": {
            "run_at": facts.run_at,
            "selection": facts.selection,
            "sources": list(facts.sources),
            "failed_sources": list(facts.failed_sources),
            "model": facts.model,
            "requests": facts.requests,
            "estimated_cost_usd": round(facts.cost_usd, 4),
            "claude_stopped": facts.claude_stopped,
            "instructions": dict(facts.instructions),
            "open_not_selected": facts.open_not_selected,
            "notes": list(facts.notes),
        },
        "counts": {
            "go": counts[Result.GO],
            "review": counts[Result.REVIEW],
            "no_go": counts[Result.NO_GO],
            "full_documents": len(reached),
            "titles_only": len(selected) - len(reached),
            "titles_only_by_reason": dict(why),
            "not_screened": len(not_screened),
            "not_assessed": len(not_assessed),
        },
        "tenders": [_tender_json(d, documents, sources, extracted) for d in decisions],
        "not_screened": [
            {"title": s.notice.title[0].value, "note": s.note, "trace": _trace(s.notice, sources)}
            for s in not_screened
        ],
    }
    return "\n".join(md), data


def _plain_value(value: object) -> str:
    if isinstance(value, (dt.date, dt.time)):
        return value.isoformat()
    raise TypeError(f"cannot write {type(value).__name__} as JSON")


def write(
    folder: Path,
    name: str,
    facts: RunFacts,
    decisions: Sequence[Decision],
    documents: Mapping[Notice, DocumentStatus],
    screening: ScreeningRun | None = None,
    extracted: Mapping[Notice, Extracted] | None = None,
) -> tuple[Path, Path]:
    markdown, data = build(facts, decisions, documents, screening, extracted)
    md_path, json_path = folder / f"{name}.md", folder / f"{name}.json"
    md_path.write_text(markdown, encoding="utf-8")
    text = json.dumps(data, ensure_ascii=False, indent=2, default=_plain_value)
    json_path.write_text(text + "\n", encoding="utf-8")
    return md_path, json_path
