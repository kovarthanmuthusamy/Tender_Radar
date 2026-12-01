"""Replay of saved answers for real Korean titles (ALIO, 2026-12-01): who may bid.

The answers were written by a stand-in agent in file mode, not by Claude Sonnet. The test
checks the path from answers to bidder limits with the project's real instructions. If the
instructions change, the request keys change and this test fails until the answers are
written again for the new instructions.
"""

from pathlib import Path

from tender_radar.assess import llm
from tender_radar.assess.assessment import Outcome, assess
from tender_radar.collect.sources.dataset import DatasetSource
from tender_radar.pipeline import load_settings

ROOT = Path(__file__).parents[1]
FIXTURE = Path(__file__).parent / "fixtures" / "sme-probe"


def test_sme_tags_are_limits_and_open_tags_are_not(tmp_path: Path) -> None:
    import shutil

    files = tmp_path / "files"
    shutil.copytree(FIXTURE / "replies", files / "replies")
    settings = load_settings(ROOT / "config")
    source = DatasetSource(FIXTURE / "dataset.json")

    def no_network(url: str, post: object = None) -> object:
        raise AssertionError(f"no request may be sent: {url}")

    notices = source.read(source.download(no_network)).notices  # type: ignore[arg-type]
    claude = llm.Claude(settings.model, llm.file_sender(files))
    results = assess(list(notices), claude, settings.assessment, settings.rules)
    assert all(a.outcome is Outcome.ASSESSED for a in results), "instructions changed?"
    limited = {
        a.notice.title[0].value: [r.quote for r in a.requirements if r.kind == "bidder_limit"]
        for a in results
    }
    for title, quotes in limited.items():
        if "(일반)" in title or "소상공인시장진흥공단" in title or "지식배움터" in title:
            assert quotes == [], title
        elif "(지역)" in title:
            assert quotes == ["(지역)"], title
        elif ("중기간" in title and "완화" not in title) or "소기업소상공인제한" in title:
            assert quotes and all("기간" in q or "소기업" in q for q in quotes), title
