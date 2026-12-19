"""The weekly series' points: which releases it measures, their locks, and each point's stamp.

The series measures the panel ``measure.py`` defines, on the same dataset
bytes, under each release in ``envs/series/points.json``: the first 2.x
release that certifies the measured file's sha256, the highest release
uploaded before each Monday from 2026-09-21 to 2026-11-23, and the newest
release on PyPI at 10:22 UTC on 2026-11-26, when ``envs/head.txt`` chose it.
``series_combine.py`` joins the points' files into the series.

This file holds everything a point's job runs, so it is on the series code
list (``SERIES_CODE``); the combiner is not.

Subcommands:

- ``points``: the Monday points, recomputed from ``envs/series/uploads.json``.
- ``lock``: writes each point's ``envs/series/<version>.txt`` and
  ``<version>.lock.txt``. A lock is ``envs/pinned.lock.txt`` with the engine
  (policyengine-us, policyengine-core and spm-calculator) and the point's
  forced packages substituted, line for line, in the pinned file's order.
- ``matrix``: prints ``versions=<json list>`` for the workflow's matrix.
- ``stamp``: inside a point's environment, writes ``environment.json`` with
  the run's identity and the hashes of the series code (``SERIES_CODE``).
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parent))

import measure  # noqa: E402
from rules import file_hashes, run_identity  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SERIES = "envs/series"
UPLOADS = f"{SERIES}/uploads.json"
POINTS = f"{SERIES}/points.json"
PINNED_LOCK = "envs/pinned.lock.txt"
ENGINE = ("policyengine-us", "policyengine-core", "spm-calculator")

# Point 1, named rather than derived: the first 2.x release that certifies
# the measured file's sha256 (DEFAULT_DATASET_SHA256 in its system.py). The
# 2.x releases before it name the same default dataset but no hash, so the
# stamp refuses them (envs/series-first-point.json). It is also the merge base
# of release/2.2.x, the backport branch whose 2.2.2 is the pinned side of the
# comparison.
FIRST_POINT = "2.2.1"
# Point 12, named rather than derived: the head release, the newest release
# on PyPI at 10:22 UTC on 2026-11-26, when envs/head.txt chose it. It equals
# envs/head.txt, and a test checks that.
LAST_POINT = "2.154.0"
# Points 2 to 11: the highest release uploaded before 00:00 UTC on each Monday.
FIRST_MONDAY = "2026-09-21"
LAST_MONDAY = "2026-11-23"


def series_code(root: Path = ROOT) -> tuple[str, ...]:
    """The files that decide what a point's run produces. Each point's run
    stamps their hashes into its ``environment.json``.

    They are the code the point's job runs (this file, ``measure.py`` and
    ``rules.py``, the only local modules they import, as a test checks), the
    workflow, ``envs/pinned.lock.txt``, from which every point's lock
    derives, ``points.json``, which the stamp and the matrix read, and each
    point's requirements and lock. ``series_combine.py`` is not among them:
    the combined files sit outside the record, and a test rebuilds them from
    the recorded points' files. Nor is ``uploads.json``: no point's job reads
    it, and a test recomputes points.json's Monday points from it.

    points.json names the point files under ``envs/series``. A test requires
    the folder to hold exactly those, points.json and uploads.json, so a
    stray local file there (a Finder ``.DS_Store``, say) fails that test by
    name and leaves the hashes alone."""
    versions = point_versions(root)
    listed = sorted([POINTS] + [f"{SERIES}/{v}{suffix}" for v in versions for suffix in (".txt", ".lock.txt")]) if versions else []
    return (
        "scripts/series_points.py",
        "scripts/measure.py",
        "scripts/rules.py",
        PINNED_LOCK,
        ".github/workflows/series.yml",
        *listed,
    )


# Releases and the Monday rule.


def version_key(version: str) -> tuple[int, ...]:
    """A plain release version as a tuple of integers, for ordering."""
    parts = version.split(".")
    if not parts or not all(part.isdigit() for part in parts):
        raise ValueError(f"not a plain release version: {version!r}")
    return tuple(int(part) for part in parts)


def utc(text: str) -> datetime:
    """An ISO 8601 time that names UTC, such as PyPI's ``...Z``."""
    moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if moment.utcoffset() != timedelta(0):
        raise ValueError(f"not a UTC time: {text!r}")
    return moment


def mondays(first: str = FIRST_MONDAY, last: str = LAST_MONDAY) -> list[str]:
    """Every Monday from ``first`` to ``last``, both included."""
    day, end = date.fromisoformat(first), date.fromisoformat(last)
    if day.weekday() != 0 or end.weekday() != 0:
        raise ValueError("the first and last days must be Mondays")
    out = []
    while day <= end:
        out.append(day.isoformat())
        day += timedelta(days=7)
    return out


def monday_points(uploads: Iterable[Mapping], days: Iterable[str]) -> list[dict]:
    """For each Monday, the highest release uploaded before 00:00 UTC that day.

    ``uploads`` holds ``{"version", "upload_time", "yanked"}`` entries. A
    backport, such as 2.2.2 on release/2.2.x, is never the highest: when it
    was uploaded, a release with a higher version already had been. Raises
    ``ValueError`` for a Monday with no release before it, for a version that
    appears twice, and when the highest release is yanked: choosing another
    in its place, which could be a backport, needs a decision.
    """
    uploads = list(uploads)
    versions = [entry["version"] for entry in uploads]
    if len(set(versions)) != len(versions):
        raise ValueError("a version appears twice")
    out = []
    for day in days:
        cutoff = datetime.combine(date.fromisoformat(day), datetime.min.time(), timezone.utc)
        before = [entry for entry in uploads if utc(entry["upload_time"]) < cutoff]
        if not before:
            raise ValueError(f"no release was uploaded before {day}")
        best = max(before, key=lambda entry: version_key(entry["version"]))
        if best["yanked"]:
            raise ValueError(f"the highest release uploaded before {day}, {best['version']}, is yanked")
        out.append({"monday": day, "version": best["version"], "upload_time": best["upload_time"]})
    return out


def load_json(name: str, root: Path = ROOT) -> dict:
    return json.loads((Path(root) / name).read_text())


def points(root: Path = ROOT) -> list[dict]:
    return load_json(POINTS, root)["points"]


def point_versions(root: Path = ROOT) -> list[str]:
    path = Path(root) / POINTS
    return [point["version"] for point in points(root)] if path.exists() else []


def point_named(version: str, root: Path = ROOT) -> dict:
    found = [point for point in points(root) if point["version"] == version]
    if len(found) != 1:
        raise SystemExit(f"envs/series/points.json has no single point {version}")
    return found[0]


SERIES_CODE = series_code()


# Locks.


def lock_pins(text: str) -> list[tuple[str, str]]:
    """Each line of a lock as ``(name, version)``, in order. A lock holds one
    ``name==version`` per line and nothing else."""
    out = []
    for line in text.splitlines():
        name, sep, version = line.partition("==")
        if not sep or not name or not version or "=" in version or line != line.strip():
            raise ValueError(f"not a name==version line: {line!r}")
        out.append((name, version))
    names = [name for name, _ in out]
    if len(set(names)) != len(names):
        raise ValueError("a package appears twice in the lock")
    return out


def build_lock(pinned: str, pins: Mapping[str, str]) -> str:
    """The pinned lock with each named package at the given version.

    The lines keep the pinned file's order, the order ``uv pip freeze``
    writes, so the workflow can diff the lock against the freeze. Raises
    ``ValueError`` for a package the pinned lock does not hold: a point never
    adds a package.
    """
    lines = lock_pins(pinned)
    unknown = sorted(set(pins) - {name for name, _ in lines})
    if unknown:
        raise ValueError(f"the pinned lock holds no {', '.join(unknown)}")
    return "".join(f"{name}=={pins.get(name, version)}\n" for name, version in lines)


def point_pins(point: Mapping) -> dict[str, str]:
    """The versions a point's lock substitutes: its engine and its forced
    packages. A forced package may not be an engine package."""
    overlap = sorted(set(point["engine"]) & set(point.get("forced", {})))
    if overlap or set(point["engine"]) != set(ENGINE):
        raise ValueError(f"point {point['version']}: the engine must be exactly {ENGINE}, and forced packages outside it")
    return {**point["engine"], **point.get("forced", {})}


def requirements(point: Mapping, count: int) -> str:
    """The point's ``<version>.txt``: what the workflow installs under the lock."""
    engine = point["engine"]
    return (
        f"# Series point {point['index']} of {count}, written by `python scripts/series_points.py lock`\n"
        "# from envs/series/points.json. The lock beside this file is\n"
        "# envs/pinned.lock.txt with this engine and the point's forced packages\n"
        "# substituted.\n" + "".join(f"{name}=={engine[name]}\n" for name in ENGINE) + "tables\n"
    )


def write_locks(root: Path = ROOT) -> list[str]:
    pinned = (Path(root) / PINNED_LOCK).read_text()
    found = points(root)
    written = []
    for point in found:
        base = Path(root) / SERIES / point["version"]
        base.with_name(f"{point['version']}.lock.txt").write_text(build_lock(pinned, point_pins(point)))
        base.with_name(f"{point['version']}.txt").write_text(requirements(point, len(found)))
        written += [f"{SERIES}/{point['version']}.txt", f"{SERIES}/{point['version']}.lock.txt"]
    return written


# The stamp each point's run writes.


def stamp(version: str, out: Path) -> dict:
    """Write ``environment.json`` for one point, inside its environment."""
    point = point_named(version)
    packages = measure.package_versions()
    differ = sorted(name for name in ENGINE if packages.get(name) != point["engine"][name])
    if differ:
        raise SystemExit(f"this environment holds other {', '.join(differ)} than point {version}")
    dataset = measure.fetch_dataset()
    default = measure.require_measured_default()
    environment = {
        "label": version,
        "series_point": point["index"],
        "packages": packages,
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "dataset": {
            "repo": measure.DATASET_REPO,
            "file": measure.DATASET_FILE,
            "revision": measure.DATASET_REVISION,
            "sha256": measure.DATASET_SHA256,
            "bytes": dataset.stat().st_size,
        },
        "release_default_dataset": default["name"],
        "release_default_dataset_sha256": default["sha256"],
        "run": run_identity(os.environ),
        "code_sha256": file_hashes(ROOT, SERIES_CODE),
    }
    out.mkdir(parents=True, exist_ok=True)
    measure.write(out / "environment.json", environment)
    return environment


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("points", help="print the Monday points recomputed from envs/series/uploads.json")
    sub.add_parser("lock", help="write every point's requirements and lock from envs/series/points.json")
    sub.add_parser("matrix", help="print versions=<json list> for the workflow")
    stamping = sub.add_parser("stamp", help="write environment.json for one point, inside its environment")
    stamping.add_argument("--version", required=True)
    stamping.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.action == "points":
        print(json.dumps(monday_points(load_json(UPLOADS)["releases"], mondays()), indent=2))
    elif args.action == "lock":
        print("\n".join(write_locks()))
    elif args.action == "matrix":
        print("versions=" + json.dumps(point_versions(), separators=(",", ":")))
    else:
        print(json.dumps(stamp(args.version, args.out), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
