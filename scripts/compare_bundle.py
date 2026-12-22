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
        "before_records": before.get("records"),
        "after_records": after.get("records"),
        "before_note": before["note"],
        "after_note": after["note"],
    }


def break_down(before: dict, after: dict, totals: dict) -> dict:
    """Split the change in household net income into its terms and a remainder.

    Each term is its effect on net income: a tax the release subtracts is
    negative. The remainder is the total less every term with a value on both
    sides, so terms and remainder always add up to the total. If a term on
    either side rests on too few records, there are no amounts and no remainder.
    """
    withheld = mb.withhold_with_small(before, after)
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
    return {"terms": terms, "remainder": None if withheld else line(*rest)}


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
        "net_income": {"period": total["period"], **break_down(*parts, total)},
        "inputs_left_on": [{"variable": name, "new": name not in left_on[0]} for name in left_on[1]],
    }


def nothing(value: float, kind: str) -> bool:
    """Whether a figure is too small to show. Two sums of the same records can
    differ in the last digits, and dollars that cancel can miss zero."""
    return abs(value) <= 5e-7 if kind == "rate" else abs(value) <= 0.5


def amount(value: float, kind: str, signed: bool = False) -> str:
    size = abs(value)
    sign = "" if nothing(value, kind) else "−" if value < 0 else "+" if signed else ""
    if kind == "rate":
        return f"{sign}{size * 100:.4f} pp" if signed else f"{sign}{size * 100:.2f}%"
    # Just under a unit, a figure would round up to 1,000.00 of the one below.
    unit, scale = next(((u, s) for u, s in (("bn", 1e9), ("m", 1e6)) if size >= 0.999995 * s), ("", 1))
    return f"{sign}{'$' if kind == 'usd' else ''}{size / scale:,.{2 if unit else 0}f}{unit}"


def table_row(label: str, entry: dict, kind: str, percent: bool = True) -> str:
    cells = [entry[f"{side}_note"] or amount(entry[side], kind) for side in ("before", "after")]
    change, relative = entry["change"], entry["relative_change"]
    moved = change is not None and not nothing(change, kind)
    cells.append(amount(change, kind, signed=True) if moved else "" if change is None else "none")
    cells.append(f"{relative:+.2%}".replace("-", "−") if percent and moved and relative is not None and not nothing(entry["before"], kind) else "")
    records = [entry.get(f"{side}_records") for side in ("before", "after")]
    cells.append(" to ".join("–" if count is None else f"{count:,}" for count in records) if any(count is not None for count in records) else "")
    return f"| {label} | " + " | ".join(cells) + " |"


def net_income_rows(net_income: dict) -> list[str]:
    """The terms that moved most, then one line for the rest and one for the remainder.

    No percentages here: a tax that rises 4% would read as a 4% fall.
    """
    terms = net_income["terms"]
    if net_income["remainder"] is None:
        small = [term["variable"] for term in terms if mb.SMALL in (term["before_note"], term["after_note"])]
        reason = f"rests on {mb.SMALL}, and the other terms would reveal it"
        return [f"| Not shown: {names(small)} {reason} | | | | | |"]
    moved = [term for term in terms if abs(term["change"] or 0) >= SHOWN_MOVE]
    rest = [term for term in terms if term["change"] is not None and term not in moved]
    failed = [term["variable"] for term in terms if term["change"] is None]
    both = [{"value": sum(term[side] for term in rest), "note": None} for side in ("before", "after")]
    lines = [
        *((f"{'less ' if term['subtracted'] else ''}`{term['variable']}`", term) for term in moved),
        (f"{len(rest)} other terms, each moving less than ${SHOWN_MOVE / 1e6:.0f}m", line(*both)),
        ("Remainder" + (f", with terms that raised an error: {names(failed)}" if failed else ""),
         net_income["remainder"]),
    ]
    return [table_row(label, entry, "usd", percent=False) for label, entry in lines]


def other_packages(before: dict, after: dict) -> list[str]:
    """Installed packages, other than those the report names, that differ between the sides."""
    old, new = (dict(item.partition("==")[::2] for item in side["freeze"]) for side in (before, after))
    return [
        f"`{name}` ({old.get(name, 'absent')} to {new.get(name, 'absent')})"
        for name in sorted(old.keys() | new.keys())
        if name not in ("policyengine", "policyengine-us", "policyengine-core") and old.get(name) != new.get(name)
    ]


def names(variables) -> str:
    return ", ".join(f"`{name}`" for name in variables) or "none"


def markdown(result: dict) -> str:
    before, after = result["before"], result["after"]
    old, new = (side["packages"]["policyengine"] for side in (before, after))
    run = before["run"]
    url = f"https://github.com/{run['github_repository']}/actions/runs/{run['github_run_id']}"
    lines = [
        f"# policyengine {old} to {new}",
        "",
        f"Computed {max(side['computed_utc'] for side in (before, after))} by "
        f"[workflow run {run['github_run_id']}]({url}).",
        "",
    ]
    for side in (before, after):
        packages, data = side["packages"], side["dataset"]
        lines.append(
            f"- policyengine {packages['policyengine']}: policyengine-us {packages['policyengine-us']}, "
            f"policyengine-core {packages['policyengine-core']}, data build `{data['build']}` at revision "
            f"`{data['revision']}` (sha256 `{data['sha256']}`)."
        )
    same = before["dataset"]["sha256"] == after["dataset"]["sha256"]
    lines += [
        "",
        "Both read the same data file, so the packages made every move. A new rule can still act on a fault in the "
        "data."
        if same
        else "They read different data files, so a move can come from the data or the packages.",
        "",
        f"Other packages that differ: {', '.join(other_packages(before, after)) or 'none'}.",
        "",
        "Records are the sample records with an amount or, for a count, those counted, before and after. A small change "
        "can rest on one or two of them.",
        "",
        f"| | {old} | {new} | Change | Change, % | Records |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    section = None
    for row in result["rows"]:
        if row["section"] != section:
            if section == "Net income":
                lines.append("| **Terms of household net income, 2026**, each as its effect on the total | | | | | |")
                lines += net_income_rows(result["net_income"])
            section = row["section"]
            lines.append(f"| **{section}** | | | | | |")
        lines.append(table_row(f"{row['label']}, {row['period']}", row, row["kind"]))

    terms, left_on = result["net_income"]["terms"], result["inputs_left_on"]
    lines += [
        "",
        "Terms of household net income that only one release has. A release can rename or split a term, so read one that "
        "disappears together with those that appear:",
        "",
        f"- {old}: {names(term['variable'] for term in terms if term['after_note'] == NOT_A_TERM)}.",
        f"- {new}: {names(term['variable'] for term in terms if term['before_note'] == NOT_A_TERM)}.",
        "",
        f"{len(left_on)} yes/no inputs in {new} default to true and are missing from its data file. Unless the loader "
        "fills one in, the model takes it as true for everyone:",
        "",
        f"- New since {old}: {names(entry['variable'] for entry in left_on if entry['new'])}.",
        f"- Already so in {old}: {names(entry['variable'] for entry in left_on if not entry['new'])}.",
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
