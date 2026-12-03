"""The account manager's report, as Markdown, and the same content as JSON.

Nothing reaches a buyer from here: the report only lists tenders for a person to approve.
Every fact shown is copied from the source or checked against it; Claude's English is
labelled. Text from tenders is shown in code spans, so it cannot add links or formatting.

The Markdown is laid out for reading: at a glance, one-line tables of GO and REVIEW tenders,
then a card for each, the NO-GO table, the notes the cards refer to, and the run's details.
"""

import datetime as dt
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tender_radar.assess.assessment import Outcome
from tender_radar.assess.requirements import Extracted, full_text
from tender_radar.collect.documents import Access, DocumentStatus
from tender_radar.core.notice import Notice
from tender_radar.decide.decision import FIT_LABELS, Decision, Fit, Result, ordered
from tender_radar.output.cards import (
    NO_EQUIPMENT_GROUP,
    REVIEW_GROUPS,
    SOON,
    SOON_DAYS,
    Entry,
    cards,
    closing_day,
    english_title,
    entries,
    review_group,
    soon,
    summary_row,
    translated,
)
from tender_radar.output.format import cell, code, tender_id, trace
from tender_radar.output.lots import lots
from tender_radar.selection.screening import ScreeningRun, Verdict

APPROVAL = (
    "**Approval required.** No buyer may be contacted about any tender in this report until "
    "a person has approved it."
)
# Every Claude translation in the report is marked "MT"; this says once what that means.
MT_KEY = "**MT** = machine translation by Claude. It is not evidence: the quoted source text is."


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
    prices_checked: str = ""
    """When the prices behind the cost estimate were last checked, per model."""
    claude_stopped: str | None = None
    instructions: Mapping[str, str] = field(default_factory=dict)
    """Instruction file name to version."""
    open_not_selected: int = 0


def _tender_json(
    decision: Decision,
    documents: Mapping[Notice, DocumentStatus],
    sources: Mapping[str, Mapping[str, Any]],
    extracted: Mapping[Notice, Extracted],
    labels: Mapping[Notice, str],
    lot_of: Mapping[int, str],
) -> dict[str, Any]:
    """One tender in the JSON report, with every fact and where it came from."""
    a, notice = decision.assessment, decision.assessment.notice
    status = documents.get(notice)
    found = extracted.get(notice)
    return {
        "id": tender_id(notice),
        "label": labels.get(notice),
        "lot_group": lot_of.get(id(decision)),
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
        "trace": trace(notice, sources),
    }


def _run_section(facts: RunFacts, counts: Counter[Result]) -> list[str]:
    """How the run went: sources, model, cost, instructions and the result counts."""
    md = [
        "## About this run",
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
        f"estimated cost ${facts.cost_usd:.2f}"
        + (f" (prices as checked: {facts.prices_checked})" if facts.prices_checked else ""),
        "- Instructions: "
        + (", ".join(f"{k} {v}" for k, v in facts.instructions.items()) or "none"),
    ]
    if facts.claude_stopped:
        md.append(f"- **Claude stopped early:** {facts.claude_stopped}")
    md += [
        f"- Results: GO {counts[Result.GO]}, REVIEW {counts[Result.REVIEW]}, "
        f"NO-GO {counts[Result.NO_GO]}",
        f"- Open tenders not selected: {facts.open_not_selected}",
        "",
    ]
    return md


NO_EQUIPMENT_NOTE = (
    "Claude found no in-scope or possibly in-scope equipment in these titles. They are "
    "REVIEW, not NO-GO, because that is not proof nothing in scope is bought."
)


def review_entries(decisions: Sequence[Decision]) -> list[tuple[str, list[Entry]]]:
    """REVIEW tenders in their groups, real doubts first, numbered R1, R2, ... across groups."""
    grouped: list[tuple[str, list[Entry]]] = []
    start = 1
    for title, _ in REVIEW_GROUPS:
        group = [d for d in decisions if review_group(d) == title]
        if group:
            numbered = entries(group, "R", start)
            grouped.append((title, numbered))
            start += len(numbered)
    return grouped


def _summary_table(
    selected: Sequence[Entry], labels: Mapping[Notice, str], review: bool
) -> list[str]:
    """One row per card, in card order."""
    header = "| # | Closes | Days left | Tender | Buyer |" + (" Why not GO |" if review else "")
    rule = "|---|---|---|---|---|" + ("---|" if review else "")
    return [header, rule, *(summary_row(e, labels, review) for e in selected), ""]


def _no_go_table(decisions: Sequence[Decision]) -> list[str]:
    """NO-GO tenders in one table, so a person can overrule any of them."""
    md = [
        "Decided by the agent alone: each has a checked reason that nothing in scope is bought. "
        "To overrule one, approve it with its ID. Each one's reasoning and trace are in the "
        "JSON report.",
        "",
        "| ID for approval | Tender | Original title | Buyer | Closes | Reason |",
        "|---|---|---|---|---|---|",
    ]
    for d in decisions:
        if d.result is Result.NO_GO:
            n = d.assessment.notice
            english = english_title(d) if translated(d) else ""
            row = [
                code(tender_id(n)),
                english,
                code(n.title[0].value),
                code(n.buyer[0].value),
                closing_day(n),
                "; ".join(d.reasons),
            ]
            md.append("| " + " | ".join(cell(value) for value in row) + " |")
    return md


def _coverage(selected: int, documents: int, text: int, titles: int) -> str:
    """The document coverage line MING asked for: full documents against titles only."""
    if not text:
        return (
            f"Of {selected} GO and REVIEW tenders, **{documents} had full documents** and "
            f"**{titles} had titles only**."
        )
    return (
        f"Of {selected} GO and REVIEW tenders, **{documents} had full documents**, "
        f"**{text} had the notice text but no documents** and **{titles} had titles only**."
    )


def _go_without_documents(some_text: bool) -> str:
    """What GO means when the documents were not reached (decision 59)."""
    where = "a title or notice text" if some_text else "a title"
    return (
        "Without full documents, GO means a strong fit by what the source shows: a reason to "
        "open the documents, not to bid. Ratings, standards and who may bid are rarely in "
        f'{where}, and are marked "not in source".'
    )


def _eligibility_notes(decisions: Sequence[Decision]) -> dict[str, int]:
    """Each distinct note on who may bid, numbered in the order the cards first show it."""
    notes: dict[str, int] = {}
    for d in decisions:
        for note in d.eligibility:
            notes.setdefault(note, len(notes) + 1)
    return notes


def _notes(notes: Mapping[str, int]) -> list[str]:
    """What the cards refer to, said once."""
    md = [
        "## Notes",
        "",
        "- **Closing dates** are as listed by the source, not by the buyer's own notice. Each "
        "card gives the source's field and text. Days left are counted from the source's run "
        f"day; {SOON} marks {SOON_DAYS} days or fewer.",
        '- **"Not in source"** means the source does not state it.',
        "- **New** means posted on the source since the previous weekday; **carried over** "
        "means posted earlier and still open. The posting date is the source's own.",
        "- **Fit classes,** decided by code from checked facts:",
        *(f"  - {int(f)} {FIT_LABELS[f]}" for f in (Fit.STRONG, Fit.POSSIBLE, Fit.WEAK, Fit.NONE)),
    ]
    if notes:
        md.append("- **Eligibility notes** (a note, not a decision):")
        md += [f"  {number}. {note}" for note, number in notes.items()]
    return [*md, ""]


def _run_time(run_at: str) -> str:
    """The run time to the minute, in UTC when the run time says so."""
    try:
        moment = dt.datetime.fromisoformat(run_at)
    except ValueError:
        return run_at
    if moment.utcoffset() == dt.timedelta(0):
        return moment.strftime("%Y-%m-%d %H:%M UTC")
    return moment.isoformat(timespec="minutes")


def build(
    facts: RunFacts,
    decisions: Sequence[Decision],
    documents: Mapping[Notice, DocumentStatus],
    screening: ScreeningRun | None = None,
    extracted: Mapping[Notice, Extracted] | None = None,
    labels: Mapping[Notice, str] | None = None,
) -> tuple[str, dict[str, Any]]:
    """The report as Markdown text and as JSON data. `labels` says whether each tender is
    new or carried over, if known."""
    extracted = extracted or {}
    labels = labels or {}
    sources = {str(s["id"]): s for s in facts.sources}
    decisions = ordered(decisions)
    counts = Counter(d.result for d in decisions)
    selected = [d for d in decisions if d.result is not Result.NO_GO]
    # Lots of one buy: each lot's JSON names the first lot of its group.
    lot_of = {
        id(d): tender_id(group[0].assessment.notice)
        for group in lots(selected)
        if len(group) > 1
        for d in group
    }
    # Document coverage: how many GO and REVIEW tenders had full documents, and why not.
    reached = [
        d
        for d in selected
        if (s := documents.get(d.assessment.notice)) and s.access is Access.FULL_DOCUMENTS
    ]
    unreached = [d for d in selected if d not in reached]
    # Of those, the tenders whose source gave notice text beyond the title, which is read.
    with_text = [d for d in unreached if full_text(d.assessment.notice)]
    why = Counter(
        str(s.why) if (s := documents.get(d.assessment.notice)) else "document status not checked"
        for d in unreached
    )
    not_screened = (
        [s for s in screening.results if s.verdict is Verdict.NOT_SCREENED] if screening else []
    )
    not_assessed = [d for d in decisions if d.assessment.outcome is Outcome.NOT_ASSESSED]
    go = [d for d in decisions if d.result is Result.GO]

    go_entries = entries(go, "G")
    reviews = review_entries(decisions)
    notes = _eligibility_notes(selected)
    closing_soon = [
        e.number
        for e in [*go_entries, *(e for _, group in reviews for e in group)]
        if soon(e.first)
    ]

    md = ["# Tender radar report", "", APPROVAL, "", MT_KEY, ""]
    md += ["## At a glance", ""]
    md.append(
        f"- **Run:** {_run_time(facts.run_at)} · sources: "
        + (", ".join(f"{s['country']} ({s['id']})" for s in facts.sources) or "none")
    )
    if facts.failed_sources:
        md.append(
            "- **Sources not read:** "
            + "; ".join(f"{s['country']} ({s['id']}): {s['reason']}" for s in facts.failed_sources)
            + ". Their tenders are missing from this report."
        )
    if facts.claude_stopped:
        md.append(f"- **Claude stopped early:** {facts.claude_stopped}")
    if not_screened or not_assessed:
        md.append(
            f"- **Problems:** not screened by Claude {len(not_screened)}, not assessed by "
            f"Claude {len(not_assessed)}; see About this run"
        )
    md.append(
        f"- **Results:** GO {counts[Result.GO]} · REVIEW {counts[Result.REVIEW]} · "
        f"NO-GO {counts[Result.NO_GO]}, of {len(decisions)} tenders assessed. "
        f"{facts.open_not_selected:,} open tenders were not selected."
    )
    md.append(
        f"- **Closing within {SOON_DAYS} days ({SOON}):** "
        + (", ".join(closing_soon) if closing_soon else "none")
    )
    md.append(
        "- **Documents:** "
        + _coverage(len(selected), len(reached), len(with_text), len(unreached) - len(with_text))
    )
    md += [f"  - {reason}: {n}" for reason, n in sorted(why.items())]
    if unreached:
        md.append(f"- {_go_without_documents(bool(with_text))}")
    md += ["", f"## GO ({counts[Result.GO]})", ""]
    md += _summary_table(go_entries, labels, review=False)
    md += [f"## REVIEW ({counts[Result.REVIEW]})", ""]
    for title, group in reviews:
        size = sum(len(e.tenders) for e in group)
        md += [f"### {title} ({size})", ""]
        if title == NO_EQUIPMENT_GROUP:
            md += [NO_EQUIPMENT_NOTE, ""]
        md += _summary_table(group, labels, review=True)
    md += ["## GO details", ""]
    md += cards(go_entries, documents, sources, extracted, labels, notes)
    md += ["## REVIEW details", ""]
    for title, group in reviews:
        md += [f"### {title}", ""]
        md += cards(group, documents, sources, extracted, labels, notes)
    md += [f"## NO-GO ({counts[Result.NO_GO]})", ""]
    md += _no_go_table(decisions)
    md += [""]
    md += _notes(notes)
    md += _run_section(facts, counts)[:-1]
    md.append(f"- Not screened by Claude: {len(not_screened)}")
    md += [f"  - {code(s.notice.title[0].value)}: {s.note}" for s in not_screened]
    md.append(f"- Not assessed by Claude: {len(not_assessed)} (listed under REVIEW)")
    md.append("- Attribution:")
    md += [f"  - {s['country']}: {s['attribution']}" for s in facts.sources]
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
            "prices_checked": facts.prices_checked,
            "claude_stopped": facts.claude_stopped,
            "instructions": dict(facts.instructions),
            "open_not_selected": facts.open_not_selected,
        },
        "counts": {
            "go": counts[Result.GO],
            "review": counts[Result.REVIEW],
            "no_go": counts[Result.NO_GO],
            "full_documents": len(reached),
            "notice_text_only": len(with_text),
            "titles_only": len(unreached) - len(with_text),
            "titles_only_by_reason": dict(why),
            "not_screened": len(not_screened),
            "not_assessed": len(not_assessed),
        },
        "tenders": [
            _tender_json(d, documents, sources, extracted, labels, lot_of) for d in decisions
        ],
        "not_screened": [
            {"title": s.notice.title[0].value, "note": s.note, "trace": trace(s.notice, sources)}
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
    labels: Mapping[Notice, str] | None = None,
) -> tuple[Path, Path]:
    """Write the Markdown and JSON report into the run folder."""
    markdown, data = build(facts, decisions, documents, screening, extracted, labels)
    md_path, json_path = folder / f"{name}.md", folder / f"{name}.json"
    md_path.write_text(markdown, encoding="utf-8")
    text = json.dumps(data, ensure_ascii=False, indent=2, default=_plain_value)
    json_path.write_text(text + "\n", encoding="utf-8")
    return md_path, json_path
