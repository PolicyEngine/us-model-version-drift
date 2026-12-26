"""Independent checks of the repaired 2.23.1 entry in CHANGELOG.md."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGE = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")


def _entry(version):
    _, _, rest = PAGE.partition(f"\n## [{version}]")
    return rest.split("\n## [", 1)[0]


def test_the_entry_has_one_line():
    bullets = [line for line in _entry("2.23.1").splitlines() if line.startswith("-")]
    assert bullets == ["- Visualization option when running tests"]


def test_no_entry_lists_single_letters():
    assert re.findall(r"^- ?.? ?$", PAGE, flags=re.MULTILINE) == []


def test_the_entries_beside_it_are_whole():
    assert "- Added support for Python 3.12" in _entry("3.0.0")
    assert "- max_value and min_value in Variable class." in _entry("2.23.0")


def test_the_releases_are_in_order_and_unique():
    versions = re.findall(r"^## \[(\d+)\.(\d+)\.(\d+)\]", PAGE, flags=re.MULTILINE)
    numbers = [tuple(map(int, version)) for version in versions]
    assert (2, 23, 1) in numbers
    assert len(set(numbers)) == len(numbers)
    assert numbers[0] == max(numbers)
