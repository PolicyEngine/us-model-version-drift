"""Check envs/series-core-changes.json against GitHub and PyPI.

For each policyengine-core release the record holds, this fetches again what
the record took from each source: the release's one bullet in CHANGELOG.md at
the tag of the record's last release, and the heading above it; the file list
of its tag-to-tag compare; how ``info.requires_dist`` on PyPI differs from the
previous release's; and each line of code the record quotes, with the def
that holds it.

``python scripts/series_core_changes.py`` compares what it fetches with the
record and exits 1 on any difference. ``--write`` writes the fetched entries,
file lists and requirement changes into the record instead. A quoted line
that no longer matches is a difference either way: the record names the line,
so only a person can choose another.

This file sits outside the series code list (``series_points.SERIES_CODE``):
no point's run reads the record. Standard library only. It makes one GitHub
request for the changelog, one per release and one per quoted file, which
fits GitHub's unauthenticated limit; GITHUB_TOKEN, when set, goes with them.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Callable, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parent))

import series_points  # noqa: E402
from series_wheels import fetch  # noqa: E402

RECORD = "envs/series-core-changes.json"
GITHUB = "https://api.github.com/repos/PolicyEngine/policyengine-core"
PYPI = "https://pypi.org/pypi/policyengine-core"
# The fields this script fetches for each release.
FIELDS = ("previous", "section", "entry", "files", "requires_dist_changes")

Get = Callable[..., bytes]


def changelog_url(tag: str) -> str:
    return f"{GITHUB}/contents/CHANGELOG.md?ref={tag}"


def compare_url(previous: str, version: str) -> str:
    return f"{GITHUB}/compare/{previous}...{version}"


def contents_url(path: str, ref: str) -> str:
    return f"{GITHUB}/contents/{path}?ref={ref}"


def pypi_url(version: str) -> str:
    return f"{PYPI}/{version}/json"


def changelog_entry(changelog: str, version: str) -> tuple[str, str]:
    """The heading and the one bullet under a release in CHANGELOG.md."""
    blocks = ("\n" + changelog).split(f"\n## [{version}] - ")
    if len(blocks) != 2:
        raise ValueError(f"CHANGELOG.md has {len(blocks) - 1} sections for {version}, not one")
    block = blocks[1].split("\n## [", 1)[0]
    sections = re.findall(r"^### (\w+)$", block, re.M)
    bullets = re.findall(r"^- (.+)$", block, re.M)
    if len(sections) != 1 or len(bullets) != 1:
        raise ValueError(f"{version}'s changelog section holds {len(sections)} headings and {len(bullets)} bullets, not one each")
    return sections[0], bullets[0]


def requires_changes(previous: list[str], current: list[str]) -> dict:
    return {"removed": sorted(set(previous) - set(current)), "added": sorted(set(current) - set(previous))}


def enclosing_def(lines: list[str], index: int) -> str | None:
    """The name of the nearest def above line ``index`` (0-based) that is
    indented less than that line, or None."""
    indent = len(lines[index]) - len(lines[index].lstrip())
    for line in reversed(lines[:index]):
        match = re.match(r"^(\s*)(?:async\s+)?def (\w+)\(", line)
        if match and len(match.group(1)) < indent:
            return match.group(2)
    return None


def quote_problems(version: str, quote: Mapping, source: str) -> list[str]:
    """How one quoted line differs from the file it quotes."""
    where = f"{version}: {quote['path']}:{quote['line']} at {quote['ref']}"
    lines = source.splitlines()
    if not 1 <= quote["line"] <= len(lines):
        return [f"{where} is past the file's {len(lines)} lines"]
    found = []
    text = lines[quote["line"] - 1].strip()
    if text != quote["text"]:
        found.append(f"{where} reads {text!r}, the record {quote['text']!r}")
    within = enclosing_def(lines, quote["line"] - 1)
    if within != quote["within"]:
        found.append(f"{where} sits in {within!r}, the record says {quote['within']!r}")
    return found


def fetched(record: Mapping, get: Get | None = None) -> tuple[dict, list[str]]:
    """What GitHub and PyPI give for each release the record holds, and how
    each quoted line differs from its file."""
    get = get or fetch
    releases = record["releases"]
    tag = list(releases)[-1]
    changelog = get(changelog_url(tag), True).decode()
    requires = {}

    def requirements(version: str) -> list[str]:
        if version not in requires:
            requires[version] = json.loads(get(pypi_url(version)))["info"]["requires_dist"] or []
        return requires[version]

    sources: dict[tuple[str, str], str] = {}
    out, problems = {}, []
    for version, release in releases.items():
        previous = release["previous"]
        section, entry = changelog_entry(changelog, version)
        compare = json.loads(get(compare_url(previous, version)))
        if compare["status"] != "ahead" or compare["behind_by"] != 0:
            problems.append(f"{version}: the compare from {previous} is {compare['status']}, {compare['behind_by']} behind")
        out[version] = {
            "previous": previous,
            "section": section,
            "entry": entry,
            "files": sorted(item["filename"] for item in compare["files"]),
            "requires_dist_changes": requires_changes(requirements(previous), requirements(version)),
        }
        for quote in release.get("code", ()):
            place = (quote["ref"], quote["path"])
            if place not in sources:
                sources[place] = get(contents_url(quote["path"], quote["ref"]), True).decode()
            problems += quote_problems(version, quote, sources[place])
    return out, problems


def differences(record: Mapping, found: Mapping) -> list[str]:
    releases = record["releases"]
    listed = [f"the record holds {list(releases)}, the sources {list(found)}"] if list(releases) != list(found) else []
    return listed + [
        f"{version}: the record has {field} {releases[version].get(field)!r}, the sources {release[field]!r}"
        for version, release in found.items()
        if version in releases
        for field in FIELDS
        if releases[version].get(field) != release[field]
    ]


def main(argv: list[str] | None = None, get: Get | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true", help="write the fetched entries, files and requirement changes into the record")
    args = parser.parse_args(argv)
    path = series_points.ROOT / RECORD
    record = json.loads(path.read_text())
    found, problems = fetched(record, get)
    for version, release in found.items():
        print(f"{version}: {release['section']}, {len(release['files'])} files, {len(record['releases'][version].get('code', ()))} quoted lines", flush=True)
    if args.write:
        for version, release in found.items():
            record["releases"].setdefault(version, {}).update(release)
        path.write_text(json.dumps(record, indent=2) + "\n")
    else:
        problems = differences(record, found) + problems
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
