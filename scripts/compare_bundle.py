"""Compare one run's managed US bundles without loading either model."""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import measure_bundle as mb  # noqa: E402
from rules import compare_values, file_hashes, run_identity, stamped_by_one_run  # noqa: E402


def panel_values(panel: dict, period: int) -> list[float]:
    metrics = mb.metrics(period)
    expected = [(variable, kind) for variable, kind, _, _ in metrics]
    rows = panel["rows"]
    if panel.get("period") != period or [(row.get("variable"), row.get("kind")) for row in rows] != expected:
        raise ValueError(f"{period}: missing, repeated or unexpected panel rows")
    for row, (variable, kind, _, unit) in zip(rows, metrics):
        if row.get("error") is not None or not mb.valid_metric(row.get("value"), unit):
            raise ValueError(f"{period}: invalid {kind} for {variable}")
    return [row["value"] for row in rows]


def validate_reform(sample: dict) -> dict:
    reform = sample.get("reform")
    if (
        sample.get("period") != 2026
        or not isinstance(reform, dict)
        or reform.get("baseline_ctc_amount") != mb.BASE_CTC
        or reform.get("change") != {mb.CTC: {mb.CTC_PERIOD: mb.REFORM_CTC}}
    ):
        raise ValueError("unexpected 2026 CTC reform")
    size = reform.get("households")
    if (
        type(size) is not int or size != mb.SAMPLE_SIZE
        or reform.get("sample_source_sha256") != mb.BUNDLES["bundle-api"]["sha256"]
        or reform.get("sample_salt") != mb.SAMPLE_SALT
        or reform.get("sample_sha256") != mb.SAMPLE_SHA256
    ):
        raise ValueError("unexpected reform sample")

    paths = reform.get("build_paths")
    if paths != {
        "derived": {"derive_calls": 2, "forced_veto_calls": 0},
        "rebuilt": {"derive_calls": 0, "forced_veto_calls": 2},
    } or any(type(n) is not int for path in paths.values() for n in path.values()):
        raise ValueError("unverified reform build paths")
    effects = reform.get("ctc_effects")
    if not isinstance(effects, dict) or effects.keys() != paths.keys():
        raise ValueError("missing reform CTC effects")
    for arm, effect in effects.items():
        if not isinstance(effect, dict):
            raise ValueError(f"{arm}: missing CTC effect")
        increased = effect.get("households_increased")
        if type(increased) is not int or not 0 < increased <= size:
            raise ValueError(f"{arm}: invalid count of households with a CTC increase")
        for key in ("weighted_change", "unweighted_change"):
            value = effect.get(key)
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError(f"{arm}: missing or invalid CTC {key}")

    counts = reform.get("differences_by_variable")
    total = reform.get("differing_households")
    if not isinstance(counts, dict) or set(counts) != set(mb.HOUSEHOLD_OUTPUTS):
        raise ValueError("unexpected reform outputs")
    if type(total) is not int or any(type(n) is not int for n in counts.values()):
        raise ValueError("reform difference counts must be integers")
    if any(n < 0 or n > total for n in counts.values()) or not 0 <= total <= min(size, sum(counts.values())):
        raise ValueError("inconsistent reform difference counts")
    derived, rebuilt = effects["derived"], effects["rebuilt"]
    if (
        abs(derived["households_increased"] - rebuilt["households_increased"]) > counts["ctc"]
        or (counts["ctc"] == 0 and derived != rebuilt)
    ):
        raise ValueError("CTC effects contradict household differences")
    return reform


def check_packages(part: dict, label: str, freeze: set[str]) -> None:
    for name, version in part["packages"].items():
        if label == "bundle-next" and name == "policyengine":
            # The Git requirement pins a commit. validate_environment checks the version.
            revision = part.get("policyengine_git_revision")
            requirement = f"policyengine @ git+https://github.com/PolicyEngine/policyengine.py@{revision}"
        else:
            requirement = f"{name}=={version}"
        if requirement not in freeze:
            raise ValueError(f"{label}: recorded {name} differs from the freeze")


def compare(root: Path, expected_run: dict | None = None) -> dict:
    environments = {}
    freezes = {}
    stamps = []
    panels = {}
    for label in mb.BUNDLES:
        folder = root / label
        lock = mb.ROOT / "envs" / f"{label}.lock.txt"
        freeze = (folder / "freeze.txt").read_bytes()
        if freeze != lock.read_bytes():
            raise ValueError(f"{label}: installed packages differ from the lock")
        freezes[label] = set(freeze.decode().splitlines())
        for period in mb.PERIODS:
            panel = json.loads((folder / f"panel-{period}.json").read_text())
            panels[label, period] = panel_values(panel, period)
            stamps.append((label, panel))

    sample = json.loads((root / "bundle-api/reform.json").read_text())
    reform = validate_reform(sample)
    stamps.append(("bundle-api", sample))
    for label, part in stamps:
        mb.validate_environment(part, label)
        check_packages(part, label, freezes[label])
    run = stamps[0][1]["run"]
    hashes = stamped_by_one_run(
        [part for _, part in stamps], "PolicyEngine/us-model-version-drift", int(run["github_run_id"])
    )
    if hashes != file_hashes(mb.ROOT, mb.MEASUREMENT_CODE):
        raise ValueError("results come from different code than this checkout")
    if expected_run is not None and run != expected_run:
        raise ValueError("results come from another workflow run or attempt")
    computed = []
    for label, part in stamps:
        when = part.get("computed_utc")
        try:
            parsed = datetime.strptime(when, "%Y-%m-%dT%H:%M:%SZ")
            if parsed.isoformat() + "Z" != when:
                raise ValueError
        except (TypeError, ValueError):
            raise ValueError(f"{label}: a results file has no canonical UTC date") from None
        computed.append(when)
        env = {
            key: value
            for key, value in part.items()
            if key not in ("rows", "period", "reform", "seconds", "computed_utc")
        }
        if part["run"] != run or env != environments.setdefault(label, env):
            raise ValueError(f"{label}: results mix environments or run attempts")

    rows = []
    for period in mb.PERIODS:
        for i, (variable, kind, name, unit) in enumerate(mb.metrics(period)):
            rows.append({
                "period": period, "variable": variable, "kind": kind, "name": name, "unit": unit,
                **compare_values(panels["bundle-api", period][i], panels["bundle-next", period][i]),
            })
    return {
        "environments": environments,
        "reform": reform,
        "rows": rows,
        "computed_utc": {"first": min(computed), "last": max(computed)},
    }


def amount(value: float, unit: str, difference: bool = False) -> str:
    sign = "−" if value < 0 else "+" if difference and value > 0 else ""
    if unit == "rate":
        return f"{sign}{abs(value) * 100:.4f}" + (" pp" if difference else "%")
    return f"{sign}{'$' if unit == 'usd' else ''}{abs(value):,.0f}"


def stamp(result: dict) -> list[str]:
    """Say which code, data and run produced the table, and when."""
    run = next(iter(result["environments"].values()))["run"]
    attempt = run.get("github_run_attempt")
    lines = [
        f"Computed {result['computed_utc']['last'][:10]} (UTC) by workflow run "
        f"{run.get('github_run_id')}" + (f", attempt {attempt}" if attempt else "") + ".",
        "",
    ]
    for label, env in result["environments"].items():
        packages, data = env["packages"], env["dataset"]
        lines.append(
            f"- {label}: policyengine {packages['policyengine']}, policyengine-us "
            f"{packages['policyengine-us']}, policyengine-core {packages['policyengine-core']}; "
            f"data build `{data['build']}` (`{data['file']}`, sha256 `{data['sha256']}`)."
        )
    return lines + [""]


def markdown(result: dict) -> str:
    lines = stamp(result) + [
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
    reform = result["reform"]
    base = reform["baseline_ctc_amount"]
    changed = reform["change"][mb.CTC][mb.CTC_PERIOD]
    effects = reform["ctc_effects"]
    counts = reform["differences_by_variable"]
    lines.extend([
        "",
        "### 2026 child tax credit check (bundle-api)",
        "",
        f"`{mb.CTC}` changed from ${base:,.0f} to ${changed:,.0f}. "
        f"Of {reform['households']:,} sampled households, calculated CTC rose over baseline for "
        f"{effects['derived']['households_increased']:,} under default derivation and "
        f"{effects['rebuilt']['households_increased']:,} under forced rebuild.",
        "",
        "| Output | Households differing between arms |",
        "|---|---:|",
        f"| CTC | {counts['ctc']:,} |",
        f"| Federal income tax | {counts['income_tax']:,} |",
        f"| Household net income | {counts['household_net_income']:,} |",
        f"| Any output | {reform['differing_households']:,} |",
    ])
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
