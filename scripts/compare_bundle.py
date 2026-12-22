"""Join the two bundles ``measure_bundle.py`` measured into one report.

    python scripts/compare_bundle.py out

Reads ``out/before`` and ``out/after``; writes ``out/comparison.json`` and
``out/comparison.md``. It reports what moved and sets no limit on it. It stops
only if a figure both releases define raised an error, or if the files don't
come from one workflow run.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import measure_bundle as mb  # noqa: E402
from rules import relative_difference, stamped_by_one_run  # noqa: E402

NOT_A_TERM = "not a term in this release"
# The table folds smaller moves into one line. The JSON file lists every term.
SHOWN_MOVE = 50e6


def load(folder: Path) -> dict:
    parts = {period: json.loads((folder / f"{period}.json").read_text()) for period in mb.ROWS}
    stamp = parts[2026]["stamp"]
    if any(part["stamp"] != stamp for part in parts.values()):
        raise ValueError(f"{folder.name}: the years ran in different environments")
    return {
        **stamp,
        "computed_utc": max(part["computed_utc"] for part in parts.values()),
        "freeze": (folder / "freeze.txt").read_text().splitlines(),
        "rows": [row for part in parts.values() for row in part["rows"]],
        "net_income_parts": parts[2026]["net_income_parts"],
        "inputs_left_on": parts[2026]["inputs_left_on"],
    }


def line(before: dict, after: dict) -> dict:
    """Two measured figures side by side, with the change where both have a value."""
    old, new = before["value"], after["value"]
    both = old is not None and new is not None
    return {
        "before": old,
        "after": new,
        "change": new - old if both else None,
        "relative_change": relative_difference(old, new),
        "before_note": before["note"],
        "after_note": after["note"],
    }


def break_down(before: dict, after: dict, totals: dict) -> dict:
    """Split the change in household net income into its terms and a remainder.

    Each term is its effect on net income: a tax the release subtracts is
    negative. The remainder is the total less every term with a value on both
    sides, so terms and remainder always add up to the total.
    """
    missing = {"times": 0, "value": 0.0, "note": NOT_A_TERM}
    terms = []
    for name in dict.fromkeys([*before, *after]):
        sides = [side.get(name, missing) for side in (before, after)]
        effects = [
            {**side, "value": None if side["value"] is None else side["value"] * side["times"]} for side in sides
        ]
        terms.append({"variable": name, "subtracted": min(side["times"] for side in sides) < 0, **line(*effects)})
    terms.sort(key=lambda term: -abs(term["change"] or 0))
    split = [term for term in terms if term["change"] is not None]
    rest = [
        {"value": totals[side] - sum(term[side] for term in split), "note": None} for side in ("before", "after")
    ]
    return {"terms": terms, "remainder": line(*rest)}


def compare(root: Path) -> dict:
    before, after = load(root / "before"), load(root / "after")
    run = before["run"]
    stamped_by_one_run([before, after], run["github_repository"], run["github_run_id"])

    rows = [
        {**{key: old[key] for key in ("period", "section", "label", "variable", "kind")}, **line(old, new)}
        for old, new in zip(before.pop("rows"), after.pop("rows"), strict=True)
    ]
    total = next(row for row in rows if row["variable"] == mb.NET_INCOME)
    parts = [side.pop("net_income_parts") for side in (before, after)]
    left_on = [side.pop("inputs_left_on") for side in (before, after)]

    # A figure one release lacks can't fail the run, whatever the other did.
    failed = [
        f"{name}: {old['note'] or 'measured'} before, {new['note'] or 'measured'} after"
        for name, old, new in [
            *((row["label"], {"note": row["before_note"]}, {"note": row["after_note"]}) for row in rows),
            *((name, parts[0][name], parts[1][name]) for name in parts[0].keys() & parts[1].keys()),
        ]
        if mb.ABSENT not in (old["note"], new["note"])
        and any((side["note"] or "").startswith(mb.ERROR) for side in (old, new))
    ]
    if failed:
        raise ValueError("figures both releases define raised errors:\n" + "\n".join(failed))
    return {
        "before": before,
        "after": after,
        "rows": rows,
        "net_income": break_down(*parts, total),
        "inputs_left_on": [{"variable": name, "new": name not in left_on[0]} for name in left_on[1]],
    }


def amount(value: float, kind: str, signed: bool = False) -> str:
    size = abs(value)
    # A sum of dollars that cancel can miss zero by a fraction of a cent.
    zero = size < 0.5 and kind != "rate"
    sign = "" if zero else "−" if value < 0 else "+" if signed else ""
    if kind == "rate":
        return f"{sign}{size * 100:.2f}{' pp' if signed else '%'}"
    unit, scale = next(((u, s) for u, s in (("bn", 1e9), ("m", 1e6)) if size >= s), ("", 1))
    return f"{sign}{'$' if kind == 'usd' else ''}{size / scale:,.{2 if unit else 0}f}{unit}"


def table_row(label: str, entry: dict, kind: str) -> str:
    cells = [
        entry[f"{side}_note"] or amount(entry[side], kind) for side in ("before", "after")
    ]
    change, relative = entry["change"], entry["relative_change"]
    # Two sums of the same dollars can differ in the last digits.
    moved = bool(change) and (kind == "rate" or abs(change) >= 0.5)
    cells.append(amount(change, kind, signed=True) if moved else "" if change is None else "none")
    cells.append(f"{relative:+.2%}".replace("-", "−") if moved and relative is not None else "")
    return f"| {label} | " + " | ".join(cells) + " |"


def net_income_rows(net_income: dict) -> list[str]:
    def one_sided(term):
        return NOT_A_TERM in (term["before_note"], term["after_note"])

    lines, folded, withheld = [], [], 0
    for term in net_income["terms"]:
        withheld += term["change"] is None
        if one_sided(term) or abs(term["change"] or 0) >= SHOWN_MOVE:
            lines.append(table_row(f"{'less ' if term['subtracted'] else ''}`{term['variable']}`", term, "usd"))
        elif term["change"] is not None:
            folded.append(term)
    if folded:
        both = [{"value": sum(term[side] for term in folded), "note": None} for side in ("before", "after")]
        label = f"{len(folded)} other terms, each moving less than ${SHOWN_MOVE / 1e6:.0f}m"
        lines.append(table_row(label, line(*both), "usd"))
    label = "Remainder" + (f", with {withheld} terms withheld or failed" if withheld else "")
    return [*lines, table_row(label, net_income["remainder"], "usd")]


def markdown(result: dict) -> str:
    before, after = result["before"], result["after"]
    names = [f"policyengine {side['packages']['policyengine']}" for side in (before, after)]
    run = before["run"]
    url = f"https://github.com/{run['github_repository']}/actions/runs/{run['github_run_id']}"
    lines = [
        f"# {names[0]} to {names[1]}",
        "",
        f"Computed {max(side['computed_utc'] for side in (before, after))} by [workflow run {run['github_run_id']}]({url}).",
        "",
    ]
    for name, side in zip(names, (before, after)):
        packages, data = side["packages"], side["dataset"]
        lines.append(
            f"- {name}: policyengine-us {packages['policyengine-us']}, policyengine-core "
            f"{packages['policyengine-core']}, data build `{data['build']}` at revision `{data['revision']}` "
            f"(sha256 `{data['sha256']}`)."
        )
    same = before["dataset"]["sha256"] == after["dataset"]["sha256"]
    lines += [
        "",
        "Both read the same data file, so every move comes from the packages." if same
        else "They read different data files, so a move can come from the data or the packages.",
        "",
        f"| | {before['packages']['policyengine']} | {after['packages']['policyengine']} | Change | |",
        "|---|---:|---:|---:|---:|",
    ]
    section = None
    for row in result["rows"]:
        if row["section"] == "Taxes" and section == "Net income":
            lines.append("| **Terms of household net income, 2026**, each as its effect on the total | | | | |")
            lines += net_income_rows(result["net_income"])
        if row["section"] != section:
            section = row["section"]
            lines.append(f"| **{section}{'' if section == 'SPM poverty' else ', 2026'}** | | | | |")
        label = f"{row['label']}, {row['period']}" if section == "SPM poverty" else row["label"]
        lines.append(table_row(label, row, row["kind"]))

    left_on = result["inputs_left_on"]
    new = [f"`{entry['variable']}`" for entry in left_on if entry["new"]]
    old = [f"`{entry['variable']}`" for entry in left_on if not entry["new"]]
    lines += [
        "",
        f"{names[1]} treats {len(left_on)} yes/no inputs as true for everyone, because they default to true and the "
        "data file does not store them.",
        "",
        f"- New since {names[0]}: {', '.join(new) or 'none'}.",
        f"- Also on in {names[0]}: {', '.join(old) or 'none'}.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", type=Path)
    root = parser.parse_args().root
    result = compare(root)
    report = markdown(result)
    mb.measure.write(root / "comparison.json", result)
    (root / "comparison.md").write_text(report)
    print(report, end="")


if __name__ == "__main__":
    main()
