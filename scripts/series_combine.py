"""Join the weekly series' points into ``series.json``, ``series.csv`` and ``series.md``.

The series measures the panel ``measure.py`` defines under each release that
``envs/series/points.json`` names, one job per point (``series_points.py``).
This combiner reports how each total changed from one point to the next and
from the first point. It reports changes only, with no tolerance and no
verdict. It requires a complete panel at each point, and ``environment.json``
files stamped by one run with one set of code hashes; a panel file carries no
stamp of its own. It reads only the points' files and the committed ones in
``envs/``, and it uses no network.

It sits outside the series code list. The recorded points' files are the
series record; the combined files sit beside them, outside the record, and a
test rebuilds them byte for byte from the recorded points' files with this
file. An edit here, the wording of ``series.md`` included, leaves the
recorded points current: rebuild the combined files and commit them::

    python scripts/series_combine.py results/series --out results/series
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import sys
from pathlib import Path
from typing import Mapping

sys.path.insert(0, str(Path(__file__).resolve().parent))

import measure  # noqa: E402
from rules import compare_values  # noqa: E402
from series_points import ENGINE, PINNED_LOCK, ROOT, lock_pins, points  # noqa: E402

# The combined files, written into one folder.
FILES = ("series.json", "series.csv", "series.md")


def freeze_versions(text: str) -> dict[str, str]:
    return dict(lock_pins(text))


def read_point(folder: Path) -> dict:
    """One point's files as the combiner reads them."""
    missing = [name for name in ("environment.json", "freeze.txt") if not (folder / name).is_file()]
    panels = sorted(folder.glob("panel-*.json"))
    if missing or not panels:
        raise ValueError(f"{folder}: no {', '.join(missing or ['panel-<period>.json'])}")
    payloads = [json.loads(path.read_text()) for path in panels]
    for path, payload in zip(panels, payloads):
        named = path.stem.removeprefix("panel-")
        if str(payload.get("period")) != named:
            raise ValueError(f"{path}: expected panel period {named}")
    return {
        "environment": json.loads((folder / "environment.json").read_text()),
        "freeze": (folder / "freeze.txt").read_text(),
        "panels": payloads,
    }


def panel_shapes() -> dict[tuple[int, str], tuple[str, str, str]]:
    """Every row a point measures, by period and id, with its variable, kind
    and unit: each of ``measure.PERIODS`` by each row of ``measure.PANEL``."""
    return {
        (period, metric_id): (variable, kind, unit)
        for period in measure.PERIODS
        for metric_id, variable, kind, unit in measure.PANEL
    }


def problems(
    series_points: list[dict],
    measured: Mapping[str, Mapping],
    pinned: Mapping[str, str],
    panel: Mapping[tuple[int, str], tuple[str, str, str]] | None = None,
) -> list[str]:
    """Everything that makes the points' files incomplete or not comparable.

    Besides the panel rows, each point must have installed its engine, and
    every other package at its ``pinned`` version or at the point's forced
    version, with no package added or missing. With ``panel``
    (:func:`panel_shapes`), each point must also hold exactly its rows, each
    with its variable, kind and unit, so a row or a period that every point
    lacks is refused too.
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
        if panel is not None:
            shaped = {(row["period"], row["id"]): (row.get("variable"), row.get("kind"), row.get("unit")) for row in rows}
            for period, metric in sorted(set(panel) - set(shaped)):
                found.append(f"{version}: the panel lacks {period} {metric}")
            for period, metric in sorted(set(shaped) - set(panel)):
                found.append(f"{version}: {period} {metric} is not a panel row")
            for key in sorted(set(shaped) & set(panel)):
                if shaped[key] != panel[key]:
                    found.append(f"{version}: {key[0]} {key[1]} has another variable, kind or unit than the panel's")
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


def combine(
    series_points: list[dict],
    measured: Mapping[str, Mapping],
    pinned: Mapping[str, str],
    panel: Mapping[tuple[int, str], tuple[str, str, str]] | None = None,
) -> dict:
    """The series as data: a pure function of the points' files.

    ``series_points`` is points.json's list, in order. ``measured`` maps each
    version to its files (:func:`read_point`). ``pinned`` is the pinned
    lock's versions: every point holds them outside its engine and forced
    packages, and the series' first point does not reconcile with the pinned
    engine. Raises ``ValueError`` when :func:`problems` finds anything;
    ``panel`` goes to it.
    """
    found = problems(series_points, measured, pinned, panel)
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
            "engine_rule_deviation": point.get("engine_rule_deviation"),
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


def core_cell(point: Mapping) -> str:
    """A point's policyengine-core, with the engine rule's core when the
    point runs another."""
    deviation = point.get("engine_rule_deviation")
    if deviation and deviation["package"] == "policyengine-core":
        return f"{point['policyengine-core']} (rule: {deviation['rule']})"
    return point["policyengine-core"]


def numbered(indexes: list[int]) -> str:
    words = [str(i) for i in indexes]
    if len(words) == 1:
        return f"Point {words[0]} runs"
    return f"Points {', '.join(words[:-1])} and {words[-1]} run"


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
    deviating = [point for point in series["points"] if point.get("engine_rule_deviation")]
    if any(point.get("engine_rule_deviation", {})["package"] != "policyengine-core" for point in deviating):
        raise ValueError("an engine rule deviation outside policyengine-core")
    cores = sorted(
        {(point["policyengine-core"], point["engine_rule_deviation"]["runs_upload_time"][:10]) for point in deviating}
    )
    deviation = (
        [
            f"- {numbered([point['index'] for point in deviating])} policyengine-core "
            + " or ".join(f"{core} (on PyPI from {day})" for core, day in cores)
            + " instead of the core the engine rule picks, which the points table gives in brackets: under the "
            "rule's core, each point's panel ran out of memory on a GitHub-hosted runner, with its RAM capped and "
            "its swap full. `envs/series/points.json` gives the run, the memory peaks and the reason."
        ]
        if deviating
        else []
    )
    if any(point["forced"] for point in series["points"]):
        outside = (
            "- Every package outside the engine stays at its version in `envs/pinned.lock.txt`, except the forced "
            "packages the points table lists, which a point's engine requires."
        )
    else:
        outside = "- Every package outside the engine stays at its version in `envs/pinned.lock.txt`."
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
        f"- The change from point 1 starts at {first['version']}, with policyengine-core {core_cell(first)} "
        f"and spm-calculator {first['spm-calculator']}. It does not reconcile with the comparison in "
        f"`results/comparison.md`, whose pinned side runs {pinned['policyengine-us']}, with policyengine-core "
        f"{pinned['policyengine-core']} and spm-calculator {pinned['spm-calculator']}.",
        *deviation,
        outside,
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
            f"{point['chosen_as']} | {core_cell(point)} | {point['spm-calculator']} | {forced} |"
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
    return "\n".join(lines).rstrip("\n")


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
    stamps = [data["environment"] for data in measured.values()]
    if stamps:
        code = stamps[0].get("code_sha256")
        if not code or any(stamp.get("code_sha256") != code for stamp in stamps):
            raise ValueError("the points have different or missing code hashes")
        # Attempt numbers may differ: GitHub can rerun some of a run's jobs.
        runs = {
            version: tuple((data["environment"].get("run") or {}).get(key) for key in ("github_repository", "github_run_id"))
            for version, data in measured.items()
        }
        # Outside GitHub Actions, series_points.py stamps a run whose values
        # are all null, and points that all lack a run agree with each other.
        unnamed = [version for version, run in runs.items() if not all(run)]
        if unnamed:
            raise ValueError(f"points that name no workflow run: {', '.join(unnamed)}")
        if len(set(runs.values())) > 1:
            raise ValueError("the points come from different workflow runs")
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
    parser.add_argument("folder", type=Path, help="a folder holding one folder per point, named for its version")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    try:
        series_points, measured = read_points(args.folder)
        pinned = freeze_versions((ROOT / PINNED_LOCK).read_text())
        series = combine(series_points, measured, pinned, panel_shapes())
    except ValueError as exc:
        raise SystemExit(str(exc))
    print(write_series(series, args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
