"""Measure the US bundle that one policyengine release installs.

    python scripts/measure_bundle.py 6.28.9
    python scripts/measure_bundle.py 6.28.9 --period 2026 --out out/after

The first form checks the version and prints what to install. The second runs
inside that installation: it builds the release's managed simulation and
writes weighted national figures for one year. ``compare_bundle.py`` joins two
bundles.

A figure that rests on fewer than 30 records is withheld here, so neither the
log nor the file holds it. If a term of net income is that small, so is every
other term: net income less the rest would give it away. An error keeps its type and place only, since its
message may quote a stored value.
"""

from __future__ import annotations

import argparse
import importlib.metadata as metadata
import json
import math
import os
import platform
import re
import sys
import traceback
import warnings
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import measure  # noqa: E402
from measure import Refusal  # noqa: E402
from rules import file_hashes, run_identity  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CODE = (
    "scripts/measure_bundle.py",
    "scripts/compare_bundle.py",
    "scripts/measure.py",
    "scripts/rules.py",
    ".github/workflows/measure-bundle.yml",
)
MIN_RECORDS = 30
ABSENT = "not in this release"
SMALL = f"under {MIN_RECORDS} records"
WITH_SMALL = f"withheld with a term {SMALL}"
ERROR = "error: "

# (section, label, variable, kind). ``usd`` is a weighted total, ``count`` the
# weighted number of units with a positive value, ``rate`` a weighted mean.
POVERTY = (
    ("SPM poverty", "People in SPM poverty", "person_in_poverty", "count"),
    ("SPM poverty", "SPM poverty rate", "person_in_poverty", "rate"),
)
ROWS = {
    2026: (
        ("Net income", "Household net income", "household_net_income", "usd"),
        ("Net income", "Household net income with health benefits (not Medicare, except Part D Extra Help where the release counts it)",
         "household_net_income_including_health_benefits", "usd"),
        ("Taxes", "Federal income tax, net of refundable credits", "income_tax", "usd"),
        ("Taxes", "Federal income tax on dependents' own returns", "dependent_income_tax", "usd"),
        ("Taxes", "State income tax, net of refundable credits", "state_income_tax", "usd"),
        ("Taxes", "Employee payroll tax", "employee_payroll_tax", "usd"),
        ("Taxes", "Self-employment tax", "self_employment_tax", "usd"),
        ("Tax credits", "EITC", "eitc", "usd"),
        ("Tax credits", "EITC, tax units", "eitc", "count"),
        ("Tax credits", "Child Tax Credit", "ctc_value", "usd"),
        ("Tax credits", "Child Tax Credit, tax units", "ctc_value", "count"),
        ("Tax credits", "Child Tax Credit, refundable part", "refundable_ctc", "usd"),
        ("Tax credits", "ACA premium tax credit available", "aca_ptc", "usd"),
        ("Tax credits", "ACA premium tax credit taken up, before the plan-premium cap",
         "assigned_aca_ptc", "usd"),
        ("Tax credits", "ACA premium tax credit taken up, tax units", "assigned_aca_ptc", "count"),
        ("Programs", "Social Security", "social_security", "usd"),
        ("Programs", "Social Security, people", "social_security", "count"),
        ("Programs", "SSI", "ssi", "usd"),
        ("Programs", "SSI, people", "ssi", "count"),
        ("Programs", "SNAP", "snap", "usd"),
        ("Programs", "SNAP, SPM units", "snap", "count"),
        ("Programs", "TANF", "tanf", "usd"),
        ("Programs", "TANF, SPM units", "tanf", "count"),
        ("Programs", "WIC", "wic", "usd"),
        ("Programs", "WIC, people", "wic", "count"),
        ("Programs", "Medicaid", "medicaid", "usd"),
        ("Programs", "Medicaid, people enrolled", "medicaid_enrolled", "count"),
        ("Programs", "CHIP", "chip", "usd"),
        ("Programs", "CHIP, people enrolled", "chip_enrolled", "count"),
        ("Programs", "Medicare, net of premiums", "medicare_cost", "usd"),
        ("Programs", "Medicare, people enrolled", "medicare_enrolled", "count"),
        ("Programs", "Part D Extra Help", "part_d_lis", "usd"),
        ("Programs", "Part D Extra Help, people", "part_d_lis", "count"),
        ("Programs", "Unemployment compensation, as reported", "unemployment_compensation", "usd"),
        ("Programs", "Housing assistance", "housing_assistance", "usd"),
        ("Programs", "Housing assistance, SPM units", "housing_assistance", "count"),
        ("Programs", "Free school meals", "free_school_meals", "usd"),
        ("Programs", "Child care subsidies", "child_care_subsidies", "usd"),
        *POVERTY,
    ),
    2024: POVERTY,
}

NET_INCOME = "household_net_income"
# The sums the breakdown opens up. Every other term stays whole.
OPENED = (
    NET_INCOME,
    "household_market_income",
    "household_benefits",
    "household_refundable_tax_credits",
    "household_tax_before_refundable_credits",
)
# This one sums a parameter list in a formula, so it declares no ``adds``.
FORMULA_LISTS = {"household_benefits": "gov.household.household_benefits"}


def exact_version(text: str) -> str:
    number = "(0|[1-9][0-9]{0,4})"
    if not re.fullmatch(rf"{number}\.{number}\.{number}", text):
        raise argparse.ArgumentTypeError("give one exact release, such as 6.28.9")
    return text


def loaded_dataset(bundle: dict) -> dict:
    """The data file the simulation says it loaded, checked against its certificate."""
    path = Path(bundle["runtime_dataset_source"])
    actual = measure.sha256_of(path)
    if {bundle["certified_data_artifact_sha256"], bundle["runtime_dataset_sha256"]} != {actual}:
        raise Refusal(f"the data file has sha256 {actual}, which its certificate does not name")
    return {
        "build": bundle["certified_data_build_id"],
        "revision": bundle["runtime_dataset_revision"],
        "uri": bundle["runtime_dataset_uri"],
        "sha256": actual,
    }


def measured(sim, variable: str, kind: str, period: int) -> dict:
    """One weighted figure or, in its place, a note that says why there is none.

    ``records`` is how many sample records the figure rests on: those with an
    amount or, for a count, those it counts.
    """
    import numpy as np

    if variable not in sim.tax_benefit_system.variables:
        return {"value": None, "note": ABSENT}
    try:
        series = sim.calculate(variable, period)
        series.weights  # A series without weights would give a sample figure.
        values = np.asarray(series, dtype=float)
        records = int(np.count_nonzero(values > 0 if kind == "count" else values))
        weighted = {"usd": series.sum, "count": (series > 0).sum, "rate": series.mean}[kind]
        value = float(weighted(skipna=False))
    except Exception as exc:
        frame = traceback.extract_tb(exc.__traceback__)[-1]
        return {"value": None, "note": f"{ERROR}{type(exc).__name__} at {Path(frame.filename).name}:{frame.lineno}"}
    # A count would pass over a missing value without a word.
    if not (np.isfinite(values).all() and math.isfinite(value)):
        return {"value": None, "note": f"{ERROR}not a finite number"}
    if kind == "rate" and not 0 <= value <= 1:
        return {"value": None, "note": f"{ERROR}a rate outside 0 to 1"}
    if 0 < records < MIN_RECORDS:
        return {"value": None, "note": SMALL}
    return {"value": value, "note": None, "records": records}


def net_income_terms(system, period: int) -> dict[str, int]:
    """How this release builds household net income: each term, and how many
    times the release adds it (or, below zero, subtracts it)."""
    terms: dict[str, int] = {}

    def children(declared) -> list[str]:
        if isinstance(declared, str):
            node = system.parameters(f"{period}-01-01")
            for key in declared.split("."):
                node = getattr(node, key)
            declared = node
        # A name that is no variable stays in the remainder.
        return [name for name in declared or () if name in system.variables]

    def visit(name: str, times: int) -> None:
        variable = system.variables[name]
        adds = children(variable.adds or FORMULA_LISTS.get(name))
        subtracts = children(variable.subtracts)
        if name in OPENED and (adds or subtracts):
            for child in adds:
                visit(child, times)
            for child in subtracts:
                visit(child, -times)
        elif name != NET_INCOME:
            terms[name] = terms.get(name, 0) + times

    visit(NET_INCOME, 1)
    return terms


def withhold_with_small(*sides: dict[str, dict]) -> bool:
    """If any side has a term on too few records, withhold every term of all of them."""
    small = any(part["note"] == SMALL for parts in sides for part in parts.values())
    if small:
        for part in (part for parts in sides for part in parts.values() if part["note"] is None):
            part.update(value=None, note=WITH_SMALL)
            part.pop("records", None)
    return small


def net_income_parts(sim, period: int) -> dict[str, dict]:
    parts = {
        name: {"times": times, **measured(sim, name, "usd", period)}
        for name, times in net_income_terms(sim.tax_benefit_system, period).items()
    }
    withhold_with_small(parts)
    return parts


def inputs_left_on(variables: dict, stored: set[str]) -> list[str]:
    """Yes/no inputs that default to true and that the data does not supply."""
    return sorted(
        name for name, variable in variables.items()
        if variable.value_type is bool and variable.default_value
        and variable.is_input_variable() and name not in stored
    )


def measure_period(sim, version: str, period: int) -> dict:
    bundle = sim.policyengine_bundle
    packages = {**measure.package_versions(), "policyengine": metadata.version("policyengine")}
    if packages["policyengine"] != version:
        raise Refusal(f"policyengine {packages['policyengine']} is installed, not {version}")
    payload = {
        "stamp": {
            "packages": packages,
            "python": platform.python_version(),
            "dataset": loaded_dataset(bundle),
            "run": run_identity(os.environ),
            "code_sha256": file_hashes(ROOT, CODE),
        },
        "rows": [],
    }
    for section, label, variable, kind in ROWS[period]:
        row = {"period": period, "section": section, "label": label, "variable": variable, "kind": kind,
               **measured(sim, variable, kind, period)}
        print(json.dumps(row), flush=True)
        payload["rows"].append(row)
    if period == 2026:
        stored = {name for names in measure.stored_columns(Path(bundle["runtime_dataset_source"])).values()
                  for name in names}
        # policyengine fills these from a stored column with an older name.
        stored |= set(bundle.get("legacy_input_renames", {}).values())
        payload["net_income_parts"] = net_income_parts(sim, period)
        payload["inputs_left_on"] = inputs_left_on(sim.tax_benefit_system.variables, stored)
    payload["computed_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("version", type=exact_version)
    parser.add_argument("--period", type=int, choices=ROWS)
    parser.add_argument("--out", type=Path, default=Path("out"))
    args = parser.parse_args()
    if args.period is None:
        print(f"policyengine[us]=={args.version}")
        return

    import policyengine as pe

    args.out.mkdir(parents=True, exist_ok=True)
    with measure.log_safe(f"cannot measure policyengine {args.version} in {args.period}"), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        payload = measure_period(pe.us.managed_microsimulation(), args.version, args.period)
        measure.write(args.out / f"{args.period}.json", payload)
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
