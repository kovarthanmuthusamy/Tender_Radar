"""The agent's steps after the shortlist: screen, assess, decide, find documents, report.

Two ways to choose what Claude assesses:
- keywords: notices with a search term match (and those held for a closing-date check)
- screened: those, plus every open notice that Claude screening flags yes or unsure
"compare" screens once, assesses everything once and writes one report for each, so the
two differ only in selection.
"""

import datetime as dt
import json
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tender_radar import report
from tender_radar.assessment import Outcome, Rules, assess, load_rules
from tender_radar.bidder_rules import BidderRules, load_bidder_rules
from tender_radar.decision import Decision, Result, decide_all
from tender_radar.documents import DocumentStatus, Site, find_documents, load_sites
from tender_radar.llm import Claude, ModelSettings, load_model_settings
from tender_radar.notice import Notice
from tender_radar.requirements import extract
from tender_radar.screening import Instructions, ScreeningRun, Verdict, load_instructions, screen
from tender_radar.search_terms import Tier
from tender_radar.shortlist import Label, Shortlist, Unmatched
from tender_radar.transport import Transport, retrying

SELECTIONS = ("none", "keywords", "screened", "compare")
LABELS = {
    "keywords": "keywords only",
    "screened": "keywords plus Claude screening",
}


# Document lookups retry once: up to 77 lookups a day, so long waits would add up.
LOOKUP_WAITS = (10.0,)


@dataclass(frozen=True)
class Settings:
    model: ModelSettings
    screening: Instructions
    assessment: Instructions
    requirements: Instructions
    rules: Rules
    sites: dict[str, Site]
    bidders: BidderRules


def load_settings(config: Path) -> Settings:
    """Read every setting before any request, so a broken file costs nothing."""
    return Settings(
        model=load_model_settings(config / "model.toml"),
        screening=load_instructions(config / "prompts" / "screening.txt"),
        assessment=load_instructions(config / "prompts" / "assessment.txt"),
        requirements=load_instructions(config / "prompts" / "requirements.txt"),
        rules=load_rules(config / "assessment.toml"),
        sites=load_sites(config / "document_sites.toml"),
        bidders=load_bidder_rules(config / "bidder_rules.toml"),
    )


@dataclass
class AgentResult:
    reports: list[Path] = field(default_factory=list)
    incomplete: list[str] = field(default_factory=list)
    """Why the result is not complete. Empty means every step worked."""


def _days_left(notice: Notice, chosen: Shortlist) -> int | None:
    window = chosen.windows.get(notice.source_id)
    if notice.closes is None or window is None:
        return None
    return (notice.closes.day - window.run_day).days


def _posted_since(item: Unmatched, day: dt.date | None) -> bool:
    posted = item.notice.posted
    return day is not None and posted is not None and posted.day >= day


def run_agent(
    selection: str,
    chosen: Shortlist,
    selection_result: dict[str, Any],
    run_dir: Path,
    settings: Settings,
    claude: Claude | None,
    transport: Transport,
    sleep: Callable[[float], None] = time.sleep,
    last_screened: dt.date | None = None,
) -> AgentResult:
    """`last_screened`: the run day of the latest complete screened run in this output folder.
    When the settings screen only new titles, titles posted on or after that day are screened
    too, so a missed or failed day loses nothing. Without one, every open title without a
    search term is screened, because no earlier run screened the older ones."""
    started = time.monotonic()
    outcome = AgentResult()
    if claude is None:
        outcome.incomplete.append("no API key was set, so nothing was screened or assessed")

    keyword_notices = [item.notice for item in chosen.selected]
    holds = {
        len(keyword_notices) + i: str(item.reason) for i, item in enumerate(chosen.manual_check)
    }
    keyword_notices += [item.notice for item in chosen.manual_check]

    screening: ScreeningRun | None = None
    flagged: list[Notice] = []
    screening_model = settings.model.screening or settings.model
    pool = list(chosen.unmatched_open)
    screen_all = last_screened is None
    only_new = settings.model.screen_only_new and not screen_all
    since_last: list[Unmatched] = []
    if only_new:
        fresh = [u for u in pool if u.label is Label.NEW]
        since_last = [
            u for u in pool if u.label is not Label.NEW and _posted_since(u, last_screened)
        ]
        pool = fresh + since_last
    scope = (
        f"{len(pool)} new of {len(chosen.unmatched_open)} open titles without a search term"
        + (
            f" (including {len(since_last)} posted since the last complete screened run, "
            f"on {last_screened})"
            if since_last
            else ""
        )
        if only_new
        else f"all {len(pool)} open titles without a search term"
        + (" (no earlier complete screened run in this output folder)" if screen_all else "")
    )
    if selection in ("screened", "compare"):
        screening = screen(
            [u.notice for u in pool],
            claude,
            settings.screening,
            use=settings.model.screening,
        )
        flagged = [
            s.notice for s in screening.results if s.verdict in (Verdict.YES, Verdict.UNSURE)
        ]
        missed = sum(s.verdict is Verdict.NOT_SCREENED for s in screening.results)
        if missed and claude is not None:
            outcome.incomplete.append(f"{missed} open notices were not screened")

    to_assess = keyword_notices + flagged
    assessments = assess(to_assess, claude, settings.assessment, settings.rules)
    # Core hits are listed first in a match, so the first hit of a core match is a core term.
    matched = [(c.notice, c.match) for c in chosen.selected]
    matched += [(m.notice, m.match) for m in chosen.manual_check]
    core = {id(n): match.hits[0].term for n, match in matched if match.tier is Tier.CORE}
    decisions = decide_all(
        assessments,
        holds,
        settings.bidders.reasons,
        lambda notice: core.get(id(notice)),
        lambda notice: _days_left(notice, chosen),
        settings.rules.review_below_days,
        settings.bidders.eligibility,
    )
    lost = sum(a.outcome is Outcome.NOT_ASSESSED for a in assessments)
    if lost and claude is not None:
        outcome.incomplete.append(f"{lost} selected notices were not assessed")

    # Only tenders Claude assessed: one it could not assess gets no lookups, so a stopped
    # run does not send a request to the source for every remaining tender.
    wanted = [
        d.assessment.notice
        for d in decisions
        if d.result is not Result.NO_GO and d.assessment.outcome is Outcome.ASSESSED
    ]
    extracted = {e.notice: e for e in extract(wanted, claude, settings.requirements)}
    unextracted = sum(e.status.startswith("not extracted") for e in extracted.values())
    if unextracted and claude is not None:
        outcome.incomplete.append(f"{unextracted} notices' requirements were not extracted")

    documents: dict[Notice, DocumentStatus] = {}
    if claude is not None:
        found = find_documents(
            wanted,
            settings.sites,
            retrying(transport, sleep, LOOKUP_WAITS),
            sleep,
            save=run_dir / "documents",
        )
        documents = {status.notice: status for status in found}
    if claude is not None and claude.stopped:
        outcome.incomplete.append(claude.stopped)

    keyword_ids = {id(n) for n in keyword_notices}
    plans: list[tuple[str, str, Sequence[Decision], ScreeningRun | None, int]] = []
    unmatched = len(chosen.unmatched_open)
    if selection in ("keywords", "compare"):
        keyword_decisions = [d for d in decisions if id(d.assessment.notice) in keyword_ids]
        name = "report-keywords" if selection == "compare" else "report"
        plans.append((name, "keywords", keyword_decisions, None, unmatched))
    if selection in ("screened", "compare"):
        name = "report-screened" if selection == "compare" else "report"
        plans.append((name, "screened", decisions, screening, unmatched - len(flagged)))

    for name, kind, chosen_decisions, screened, not_selected in plans:
        facts = report.RunFacts(
            run_at=str(selection_result["rule"]["run_at"]),
            selection=(
                f"{LABELS[kind]} ({screening_model.model}; {scope})"
                if kind == "screened"
                else LABELS[kind]
            ),
            sources=selection_result["sources"],
            failed_sources=selection_result["failed_sources"],
            model=settings.model.model if claude else "",
            requests=claude.requests if claude else 0,
            cost_usd=claude.spent_usd if claude else 0.0,
            claude_stopped=claude.stopped if claude else None,
            instructions={
                "screening": settings.screening.version,
                "assessment": settings.assessment.version,
                "requirements": settings.requirements.version,
            },
            open_not_selected=not_selected,
            notes=tuple(
                note.text
                for note in settings.bidders.notes
                if any(s["id"] == note.source for s in selection_result["sources"])
            ),
        )
        md, _ = report.write(run_dir, name, facts, chosen_decisions, documents, screened, extracted)
        outcome.reports.append(md)

    summary = {
        "selection": selection,
        "seconds": round(time.monotonic() - started, 1),
        "model": settings.model.model,
        "claude_requests": claude.requests if claude else 0,
        "estimated_cost_usd": round(claude.spent_usd, 4) if claude else 0.0,
        "keyword_selected": len(keyword_notices),
        "screened": 0 if screening is None else len(screening.results),
        "screening_model": None if screening is None else screening_model.model,
        "screening_scope": None if screening is None else scope,
        "screening_flagged": len(flagged),
        "screening_problems": [] if screening is None else list(screening.problems),
        "assessed": len(assessments) - lost,
        "not_assessed": lost,
        "requirement_extractions": sum(e.status == "extracted" for e in extracted.values()),
        "document_lookups": len(documents),
        "incomplete": outcome.incomplete,
        "reports": [p.name for p in outcome.reports],
    }
    (run_dir / "agent.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return outcome
