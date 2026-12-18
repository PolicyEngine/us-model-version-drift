"""Compare one run's managed US bundles without loading either model."""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import measure_bundle as mb  # noqa: E402
from rules import compare_values, file_hashes, run_identity, stamped_by_one_run  # noqa: E402


def panel_values(panel: dict, period: int) -> list[float]:
    expected = [(variable, kind) for variable, kind, _, _ in mb.metrics(period)]
    rows = panel["rows"]
    if panel["period"] != period or [(row["variable"], row["kind"]) for row in rows] != expected:
        raise ValueError(f"{period}: missing, repeated or unexpected panel rows")
    for row in rows:
        value = row.get("value")
        if row.get("error") is not None or type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError(f"{period}: no finite value for {row['variable']}")
    return [row["value"] for row in rows]


def compare(root: Path, expected_run: dict | None = None) -> dict:
    environments = {}
    stamps = []
    panels = {}
    for label in mb.BUNDLES:
        folder = root / label
        lock = mb.ROOT / "envs" / f"{label}.lock.txt"
        if (folder / "freeze.txt").read_bytes() != lock.read_bytes():
            raise ValueError(f"{label}: installed packages differ from the lock")
        for period in mb.PERIODS:
            panel = json.loads((folder / f"panel-{period}.json").read_text())
            panels[label, period] = panel_values(panel, period)
            stamps.append((label, panel))

    sample = json.loads((root / "bundle-api/reform.json").read_text())
    reform = sample["reform"]
    counts = reform["differences_by_variable"]
    total = reform["differing_households"]
    if (
        sample["period"] != 2026 or reform["households"] != mb.SAMPLE_SIZE
        or set(counts) != set(mb.HOUSEHOLD_OUTPUTS)
        or not all(type(n) is int and 0 <= n <= total for n in counts.values())
        or not 0 <= total <= min(mb.SAMPLE_SIZE, sum(counts.values()))
    ):
        raise ValueError("incomplete or inconsistent 2026 reform check")
    stamps.append(("bundle-api", sample))
    run = stamps[0][1]["run"]
    hashes = stamped_by_one_run(
        [part for _, part in stamps], "PolicyEngine/us-model-version-drift", int(run["github_run_id"])
    )
    if hashes != file_hashes(mb.ROOT, mb.MEASUREMENT_CODE):
        raise ValueError("results come from different code than this checkout")
    if expected_run is not None and run != expected_run:
        raise ValueError("results come from another workflow run or attempt")
    for label, part in stamps:
        mb.validate_environment(part, label)
        env = {key: value for key, value in part.items() if key not in ("rows", "period", "reform", "seconds")}
        if part["run"] != run or env != environments.setdefault(label, env):
            raise ValueError(f"{label}: results mix environments or run attempts")

    rows = []
    for period in mb.PERIODS:
        for i, (variable, kind, name, unit) in enumerate(mb.metrics(period)):
            rows.append({
                "period": period, "variable": variable, "kind": kind, "name": name, "unit": unit,
                **compare_values(panels["bundle-api", period][i], panels["bundle-next", period][i]),
            })
    return {"environments": environments, "reform": reform, "rows": rows}


def amount(value: float, unit: str, difference: bool = False) -> str:
    sign = "−" if value < 0 else "+" if difference and value > 0 else ""
    if unit == "rate":
        return f"{sign}{abs(value) * 100:.4f}" + (" pp" if difference else "%")
    return f"{sign}{'$' if unit == 'usd' else ''}{abs(value):,.0f}"


def markdown(result: dict) -> str:
    lines = [
        "| Year | Output | bundle-api | bundle-next | Difference | Change |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for row in result["rows"]:
        unit = row["unit"]
        ratio = row["relative_difference"]
        change = "n/a" if ratio is None else f"{ratio:+.3%}".replace("-", "−")
        lines.append(
            f"| {row['period']} | {row['name']} | {amount(row['baseline'], unit)} "
            f"| {amount(row['tested'], unit)} | {amount(row['difference'], unit, True)} "
            f"| {change} |"
        )
    return "\n".join(lines) + "\n"


def write(out: Path, result: dict) -> str:
    report = markdown(result)
    data = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
    out.mkdir(parents=True, exist_ok=True)
    files = {out / "comparison.json": data, out / "comparison.md": report}
    if any(path.exists() or path.is_symlink() for path in files):
        raise FileExistsError("refusing to replace an existing comparison")
    for path, content in files.items():
        with path.open("x") as handle:
            handle.write(content)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    expected_run = run_identity(os.environ) if os.environ.get("GITHUB_RUN_ID") else None
    print(write(args.out, compare(args.root, expected_run)), end="")
