"""The committed example reports carry no contact details of buyer staff.

The test datasets are built with contact points left out, but notice text can still name a
person's email or telephone number. Anything committed under examples/ is scanned here.
"""

import re
from pathlib import Path

import pytest

EXAMPLES = Path(__file__).parents[1] / "examples"
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# International (+44 20 7946 0000) or national (020 7946 0000, 01234 567890) numbers.
# Notice references such as 054864-2026 do not match.
PHONE = re.compile(
    r"(?<![\w-])(?:\+\d{1,3}[\s-]?(?:\(0\))?[\s-]?\d{2,4}[\s-]?|\(?0\d{2,4}\)?\s)"
    r"\d{3,4}[\s-]?\d{3,4}(?![\w-])"
)


def files() -> list[Path]:
    return sorted(p for p in EXAMPLES.rglob("*") if p.is_file())


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("Contact j.smith@council.gov.uk for details", True),
        ("Telephone: +44 (0)20 7946 0000", True),
        ("Call 01234 567890", True),
        ("Notice 054864-2026, CPV 31214000, rated 400 A", False),
    ],
)
def test_the_scan_finds_emails_and_phone_numbers(text: str, found: bool) -> None:
    assert bool(EMAIL.search(text) or PHONE.search(text)) is found


def test_examples_exist() -> None:
    assert files(), "examples/ is empty"


@pytest.mark.parametrize("path", files(), ids=lambda p: str(p.relative_to(EXAMPLES)))
def test_no_email_or_phone_number_in_an_example(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    hits = [m.group() for m in (*EMAIL.finditer(text), *PHONE.finditer(text))]
    assert hits == [], f"contact details in {path.name}: {hits[:5]}"
