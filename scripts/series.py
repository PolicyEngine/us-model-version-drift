"""The weekly series: the panel on one dataset under a run of policyengine-us releases.

The series measures the panel ``measure.py`` defines, on the same dataset
bytes, under each release in ``envs/series/points.json``: the release the
default dataset shipped with, the highest release uploaded before each Monday
from 2026-09-21 to 2026-11-23, and the head release on the measurement day.
It reports how each total changed from one point to the next and from the
first point. It reports changes only, with no tolerance and no verdict.

Subcommands:

- ``points``: the Monday points, recomputed from ``envs/series/uploads.json``.
- ``lock``: writes each point's ``envs/series/<version>.txt`` and
  ``<version>.lock.txt``. A lock is ``envs/pinned.lock.txt`` with the engine
  (policyengine-us, policyengine-core and spm-calculator) and the point's
  forced packages substituted, line for line, in the pinned file's order.
- ``matrix``: prints ``versions=<json list>`` for the workflow's matrix.
- ``stamp``: inside a point's environment, writes ``environment.json`` with
  the run's identity and the hashes of the series code (``SERIES_CODE``).
- ``combine``: joins the points' files into ``series.json``, ``series.csv``
  and ``series.md``. It reads only those files and the committed ones in
  ``envs/``; it uses no network.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import os
import platform
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parent))

import measure  # noqa: E402
from rules import compare_values, file_hashes, run_identity  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SERIES = "envs/series"
UPLOADS = f"{SERIES}/uploads.json"
POINTS = f"{SERIES}/points.json"
PINNED_LOCK = "envs/pinned.lock.txt"
ENGINE = ("policyengine-us", "policyengine-core", "spm-calculator")

# Point 1, named rather than derived: the release the national default
# dataset shipped with, and the merge base of the release/2.2.x backport
# branch (whose 2.2.2 is the pinned side of the comparison).
FIRST_POINT = "2.2.1"
# Point 12, named rather than derived: the head release on the measurement
# day, 2026-11-26. It equals envs/head.txt, and a test checks that.
LAST_POINT = "2.154.0"
# Points 2 to 11: the highest release uploaded before 00:00 UTC on each Monday.
FIRST_MONDAY = "2026-09-21"
LAST_MONDAY = "2026-11-23"


def series_code(root: Path = ROOT) -> tuple[str, ...]:
    """The files that decide what a series run produces. Each point's run
    stamps their hashes into its ``environment.json``. ``envs/pinned.lock.txt``
    is among them because every point's lock derives from it.

    points.json names the files under ``envs/series``: itself, uploads.json,
    and each point's requirements and lock. A test requires the folder to
    hold exactly those, so a stray local file there (a Finder ``.DS_Store``,
    say) fails that test by name and leaves the hashes alone."""
    versions = point_versions(root)
    listed = sorted([UPLOADS, POINTS] + [f"{SERIES}/{v}{suffix}" for v in versions for suffix in (".txt", ".lock.txt")]) if versions else []
    return (
        "scripts/series.py",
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
        f"# Series point {point['index']} of {count}, written by `python scripts/series.py lock`\n"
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


# The combiner.


def freeze_versions(text: str) -> dict[str, str]:
    return dict(lock_pins(text))


def read_point(folder: Path) -> dict:
    """One point's files as the combiner reads them."""
    missing = [name for name in ("environment.json", "freeze.txt") if not (folder / name).is_file()]
    panels = sorted(folder.glob("panel-*.json"))
    if missing or not panels:
        raise ValueError(f"{folder}: no {', '.join(missing or ['panel-<period>.json'])}")
    return {
        "environment": json.loads((folder / "environment.json").read_text()),
        "freeze": (folder / "freeze.txt").read_text(),
        "panels": [json.loads(path.read_text()) for path in panels],
    }


def problems(series_points: list[dict], measured: Mapping[str, Mapping], pinned: Mapping[str, str]) -> list[str]:
    """Everything that makes the points' files incomplete or not comparable.

    Besides the panel rows, each point must have installed its engine, and
    every other package at its ``pinned`` version or at the point's forced
    version, with no package added or missing.
    """
    found = []
    versions = [point["version"] for point in series_points]
    if len(versions) < 2:
        found.append("a series needs at least two points")
    for version in sorted(set(versions) ^ set(measured)):
        found.append(f"point {version} is in {'points.json' if version in versions else 'the files'} only")
    if found:
        return found
    keys = None
    shapes: dict = {}
    for point in series_points:
        version = point["version"]
        data = measured[version]
        environment = data["environment"]
        if environment.get("label") != version:
            found.append(f"{version}: environment.json is labelled {environment.get('label')}")
        try:
            frozen = freeze_versions(data["freeze"])
        except ValueError as exc:
            found.append(f"{version}: freeze.txt: {exc}")
            frozen = {}
        packages = environment.get("packages") or {}
        for name in ENGINE:
            if packages.get(name) != point["engine"][name]:
                found.append(f"{version}: environment.json has {name} {packages.get(name)}")
            if frozen.get(name) != point["engine"][name]:
                found.append(f"{version}: freeze.txt has {name} {frozen.get(name)}")
        if frozen:
            for name in sorted(set(frozen) ^ set(pinned)):
                found.append(f"{version}: {name} is in {'freeze.txt' if name in frozen else 'the pinned lock'} only")
            forced = point.get("forced", {})
            for name in sorted(set(frozen) & set(pinned) - set(ENGINE)):
                if frozen[name] != forced.get(name, pinned[name]):
                    found.append(f"{version}: freeze.txt has {name} {frozen[name]}, not {forced.get(name, pinned[name])}")
        if environment.get("release_default_dataset") != measured[versions[0]]["environment"].get("release_default_dataset"):
            found.append(f"{version}: the release names another default dataset than point 1's")
        measured_sha = (environment.get("dataset") or {}).get("sha256")
        if measured_sha != measure.DATASET_SHA256:
            found.append(f"{version}: measured another dataset ({measured_sha})")
        if environment.get("release_default_dataset_sha256") != measure.DATASET_SHA256:
            found.append(f"{version}: the release certifies another default dataset")
        rows = [row for payload in data["panels"] for row in payload["rows"]]
        here = [(row["period"], row["id"]) for row in rows]
        if len(set(here)) != len(here):
            found.append(f"{version}: a panel row appears twice")
        for row in rows:
            value = row.get("value")
            if row.get("error") is not None or not isinstance(value, float) or not math.isfinite(value):
                found.append(f"{version}: {row['period']} {row['id']} has no value ({row.get('error')})")
            shape = (row.get("variable"), row.get("kind"), row.get("unit"))
            if shapes.setdefault((row["period"], row["id"]), shape) != shape:
                found.append(f"{version}: panel row {row['period']} {row['id']} differs in its variable, kind or unit")
        if keys is None:
            keys = set(here)
        for key in sorted(set(here) ^ keys):
            found.append(f"panel row {key} is measured at some points only")
    return found


def step_changes(before: Mapping[str, str], after: Mapping[str, str]) -> list[dict]:
    """Every package whose version differs between two points' freezes,
    engine first."""
    names = sorted(set(before) | set(after), key=lambda name: (name not in ENGINE, ENGINE.index(name) if name in ENGINE else 0, name))
    return [
        {"package": name, "from": before.get(name), "to": after.get(name)}
        for name in names
        if before.get(name) != after.get(name)
    ]


def combine(series_points: list[dict], measured: Mapping[str, Mapping], pinned: Mapping[str, str]) -> dict:
    """The series as data: a pure function of the points' files.

    ``series_points`` is points.json's list, in order. ``measured`` maps each
    version to its files (:func:`read_point`). ``pinned`` is the pinned
    lock's versions: every point holds them outside its engine and forced
    packages, and the series' first point does not reconcile with the pinned
    engine. Raises ``ValueError`` when :func:`problems` finds anything.
    """
    found = problems(series_points, measured, pinned)
    if found:
        raise ValueError("the points' files are not complete and alike:\n  " + "\n  ".join(found))
    versions = [point["version"] for point in series_points]
    frozen = {version: freeze_versions(measured[version]["freeze"]) for version in versions}
    out_points = [
        {
            "index": point["index"],
            "version": point["version"],
            "upload_time": point["upload_time"],
            "monday": point["monday"],
            "chosen_as": point["why"],
            "policyengine-core": point["engine"]["policyengine-core"],
            "spm-calculator": point["engine"]["spm-calculator"],
            "forced": point.get("forced", {}),
        }
        for point in series_points
    ]
    steps = []
    for before, after in zip(series_points, series_points[1:]):
        steps.append(
            {
                "from": before["version"],
                "to": after["version"],
                "from_index": before["index"],
                "to_index": after["index"],
                "changes": step_changes(frozen[before["version"]], frozen[after["version"]]),
                "unchanged_engine": [
                    {"package": name, "version": after["engine"][name]}
                    for name in ENGINE
                    if before["engine"][name] == after["engine"][name]
                ],
            }
        )
    first = measured[versions[0]]
    index = {
        version: {(row["period"], row["id"]): row for payload in measured[version]["panels"] for row in payload["rows"]}
        for version in versions
    }
    # The first point's order: its panel files by name, each in panel order.
    order = sorted(
        ((row["period"], row["id"]) for payload in first["panels"] for row in payload["rows"]),
        key=lambda key: key[0],
    )
    rows = []
    for period, metric in order:
        row0 = index[versions[0]][(period, metric)]
        values = [index[version][(period, metric)]["value"] for version in versions]
        rows.append(
            {
                "period": period,
                "id": metric,
                "variable": row0["variable"],
                "kind": row0["kind"],
                "unit": row0["unit"],
                "values": [{"version": version, "value": value} for version, value in zip(versions, values)],
                "steps": [
                    {"from": a, "to": b, **pick(compare_values(x, y))}
                    for (a, x), (b, y) in zip(zip(versions, values), zip(versions[1:], values[1:]))
                ],
                "cumulative": [
                    {"from": versions[0], "to": b, **pick(compare_values(values[0], y))}
                    for b, y in zip(versions[1:], values[1:])
                ],
            }
        )
    return {
        "dataset": first["environment"]["dataset"],
        "release_default_dataset": first["environment"]["release_default_dataset"],
        "pinned": {name: pinned.get(name) for name in ENGINE},
        "points": out_points,
        "steps": steps,
        "rows": rows,
    }


def pick(comparison: Mapping) -> dict:
    return {"difference": comparison["difference"], "relative_difference": comparison["relative_difference"]}


CSV_FIELDS = (
    "period",
    "id",
    "variable",
    "kind",
    "unit",
    "point",
    "version",
    "value",
    "step_difference",
    "step_relative_difference",
    "cumulative_difference",
    "cumulative_relative_difference",
)


def csv_text(series: Mapping) -> str:
    handle = io.StringIO()
    writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, lineterminator="\n")
    writer.writeheader()
    numbers = {point["version"]: point["index"] for point in series["points"]}
    for row in series["rows"]:
        for position, value in enumerate(row["values"]):
            step = row["steps"][position - 1] if position else {}
            total = row["cumulative"][position - 1] if position else {}
            writer.writerow(
                {
                    **{key: row[key] for key in ("period", "id", "variable", "kind", "unit")},
                    "point": numbers[value["version"]],
                    "version": value["version"],
                    "value": value["value"],
                    "step_difference": step.get("difference"),
                    "step_relative_difference": step.get("relative_difference"),
                    "cumulative_difference": total.get("difference"),
                    "cumulative_relative_difference": total.get("relative_difference"),
                }
            )
    return handle.getvalue()


UNIT_NAMES = {"usd": "dollars", "spm_units": "SPM units", "people": "people"}


def amount(value: float | None, unit: str) -> str:
    """Dollars in billions, counts in millions; an exact zero is ``0``."""
    if value is None:
        return "n/a"
    if value == 0:
        return "0"
    sign = "−" if value < 0 else ""
    if unit == "usd":
        return f"{sign}${abs(value) / 1e9:,.2f}bn"
    return f"{sign}{abs(value) / 1e6:,.2f}m"


def change(comparison: Mapping) -> str:
    """A relative change; an exact zero change is ``0``, and a change from
    zero has no ratio."""
    if comparison["difference"] == 0:
        return "0"
    if comparison["relative_difference"] is None:
        return "n/a"
    return f"{comparison['relative_difference'] * 100:+.2f}%".replace("-", "−")


def describe(changes: list[dict], name: str, unchanged: list[dict]) -> str:
    for item in changes:
        if item["package"] == name:
            return f"{item['from']} → {item['to']}"
    for item in unchanged:
        if item["package"] == name:
            return f"{item['version']}, unchanged"
    return "n/a"


def markdown(series: Mapping) -> str:
    first, last = series["points"][0], series["points"][-1]
    pinned = series["pinned"]
    spm_steps = [
        f"{step['from']} → {step['to']}"
        for step in series["steps"]
        if any(c["package"] == "spm-calculator" for c in step["changes"])
    ]
    if not spm_steps:
        spm = "at no step, spm-calculator"
    elif len(spm_steps) == 1:
        spm = f"at one step ({spm_steps[0]}), spm-calculator"
    else:
        spm = f"at {len(spm_steps)} steps ({', '.join(spm_steps)}), spm-calculator"
    others = sorted({c["package"] for step in series["steps"] for c in step["changes"] if c["package"] not in ENGINE})
    also = f" ({', '.join(others)} also {'changes' if len(others) == 1 else 'change'} at a step)" if others else ""
    core_steps = sum(any(c["package"] == "policyengine-core" for c in step["changes"]) for step in series["steps"])
    if core_steps == len(series["steps"]):
        core = "Each step mixes changes in policyengine-us, policyengine-core"
    else:
        core = (
            f"Each step changes policyengine-us; {core_steps} of the {len(series['steps'])} steps also change "
            "policyengine-core"
        )
    dataset = series["dataset"]
    columns = [str(point["index"]) for point in series["points"]]
    lines = [
        "# Weekly series",
        "",
        f"This file gives the aggregate panel on one dataset under {len(series['points'])} policyengine-us releases, "
        f"from {first['version']} (uploaded {first['upload_time'][:10]}) to {last['version']} "
        f"(uploaded {last['upload_time'][:10]}). Each value sums weighted dollars or counts weighted units, as its "
        "row's unit says. The tables give each value, its change from the previous point and its change from point 1. "
        "`series.csv` and `series.json` hold every value and change in full precision.",
        "",
        f"- Dataset: `{dataset['file']}` at `{dataset['revision']}`, sha256 `{dataset['sha256'][:12]}…`, the same "
        "bytes at every point. Every release certifies that hash for its own default dataset "
        f"(`{series['release_default_dataset']}`).",
        f"- {core}, and, {spm}. The table of steps lists every package whose installed version changes{also}.",
        f"- The change from point 1 starts at {first['version']}, with policyengine-core {first['policyengine-core']} "
        f"and spm-calculator {first['spm-calculator']}. It does not reconcile with the comparison in "
        f"`results/comparison.md`, whose pinned side runs {pinned['policyengine-us']}, with policyengine-core "
        f"{pinned['policyengine-core']} and spm-calculator {pinned['spm-calculator']}.",
        "- Every package outside the engine stays at its version in `envs/pinned.lock.txt`, except the forced "
        "packages the points table lists, which a point's engine requires.",
        "- A change of `0` means exactly zero. A change from zero has no ratio, so the tables show `n/a`.",
        "",
        "## Points",
        "",
        "| # | policyengine-us | Uploaded (UTC) | Chosen as | policyengine-core | spm-calculator | Forced |",
        "|---|---|---|---|---|---|---|",
    ]
    for point in series["points"]:
        forced = ", ".join(f"{name} {version}" for name, version in sorted(point["forced"].items())) or "none"
        lines.append(
            f"| {point['index']} | {point['version']} | {point['upload_time'][:16].replace('T', ' ')} | "
            f"{point['chosen_as']} | {point['policyengine-core']} | {point['spm-calculator']} | {forced} |"
        )
    lines += [
        "",
        "## Steps",
        "",
        "| Step | policyengine-us | policyengine-core | spm-calculator | Other packages |",
        "|---|---|---|---|---|",
    ]
    for step in series["steps"]:
        other = ", ".join(f"{c['package']} {c['from']} → {c['to']}" for c in step["changes"] if c["package"] not in ENGINE)
        lines.append(
            f"| {step['from_index']} → {step['to_index']} | "
            + " | ".join(describe(step["changes"], name, step["unchanged_engine"]) for name in ENGINE)
            + f" | {other or 'none'} |"
        )
    lines.append("")
    tables = (
        ("Values", lambda row: [amount(v["value"], row["unit"]) for v in row["values"]], columns),
        ("Change from the previous point", lambda row: [change(s) for s in row["steps"]], columns[1:]),
        ("Change from the previous point, in the row's unit", lambda row: [amount(s["difference"], row["unit"]) for s in row["steps"]], columns[1:]),
        ("Change from point 1", lambda row: [change(s) for s in row["cumulative"]], columns[1:]),
        ("Change from point 1, in the row's unit", lambda row: [amount(s["difference"], row["unit"]) for s in row["cumulative"]], columns[1:]),
    )
    for period in sorted({row["period"] for row in series["rows"]}):
        rows = [row for row in series["rows"] if row["period"] == period]
        lines += [f"## {period}", ""]
        for title, cells, heads in tables:
            lines += [
                f"### {title}, {period}",
                "",
                "| Row | Unit | " + " | ".join(heads) + " |",
                "|---|---|" + "---|" * len(heads),
            ]
            for row in rows:
                lines.append(f"| {row['id']} | {UNIT_NAMES[row['unit']]} | " + " | ".join(cells(row)) + " |")
            lines.append("")
    return "\n".join(lines)


def read_points(folder: Path, root: Path = ROOT) -> tuple[list[dict], dict[str, dict]]:
    """points.json's points and each point's files under ``folder/<version>``.
    Refuses a folder for a version points.json does not name."""
    series_points = points(root)
    versions = {point["version"] for point in series_points}
    extra = sorted(p.name for p in folder.iterdir() if p.is_dir() and p.name not in versions)
    if extra:
        raise ValueError(f"{folder} holds folders for no point: {', '.join(extra)}")
    measured = {}
    for point in series_points:
        if (folder / point["version"]).is_dir():
            measured[point["version"]] = read_point(folder / point["version"])
    return series_points, measured


def write_series(series: Mapping, out: Path) -> str:
    out.mkdir(parents=True, exist_ok=True)
    (out / "series.json").write_text(json.dumps(series, indent=2, sort_keys=True) + "\n")
    (out / "series.csv").write_text(csv_text(series))
    text = markdown(series)
    (out / "series.md").write_text(text + "\n")
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("points", help="print the Monday points recomputed from envs/series/uploads.json")
    sub.add_parser("lock", help="write every point's requirements and lock from envs/series/points.json")
    sub.add_parser("matrix", help="print versions=<json list> for the workflow")
    stamping = sub.add_parser("stamp", help="write environment.json for one point, inside its environment")
    stamping.add_argument("--version", required=True)
    stamping.add_argument("--out", required=True, type=Path)
    combining = sub.add_parser("combine", help="join the points' files into series.json, series.csv and series.md")
    combining.add_argument("folder", type=Path, help="a folder holding one folder per point, named for its version")
    combining.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.action == "points":
        print(json.dumps(monday_points(load_json(UPLOADS)["releases"], mondays()), indent=2))
    elif args.action == "lock":
        print("\n".join(write_locks()))
    elif args.action == "matrix":
        print("versions=" + json.dumps(point_versions(), separators=(",", ":")))
    elif args.action == "stamp":
        print(json.dumps(stamp(args.version, args.out), indent=2))
    else:
        try:
            series_points, measured = read_points(args.folder)
            pinned = freeze_versions((ROOT / PINNED_LOCK).read_text())
            series = combine(series_points, measured, pinned)
        except ValueError as exc:
            raise SystemExit(str(exc))
        print(write_series(series, args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
