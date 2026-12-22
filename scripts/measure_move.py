"""Measure one bundle for a comparison of two pins on the same data build.

Scratch script for the 2026-12-21 re-evaluation of the bundling plan. Parts:

- ``2024`` / ``2026``: weighted national totals, with household net income
  broken into its components, so a move can be traced to a programme.
- ``sample``: the same 2026 rows on the 2,000 households policyengine.py's own
  compatibility check draws. Shows what a comparison on that sample would see.
- ``replay``: the same sample with everyone eligible taking up WIC, the effect
  the stored ``would_claim_wic`` draw had when no release read it.
"""

from __future__ import annotations

import argparse
import importlib.metadata as metadata
import json
import math
import os
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import measure  # noqa: E402
from rules import file_hashes, run_identity  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SHA256 = "23f749c812fca2c4674a51ec82d9e03c223816d26f72f3617f3856d602647f08"
EXPECTED = {"move-prev": "2.145.3", "move-next": "2.230.2", "bundle-api": "2.2.3"}
#: The bundle the app runs today is certified on the September data.
DATA = {"bundle-api": "6496cc4393d4d3c6574f76eca231de5898c803b9067645591fd5c4d3e65aee84"}
#: policyengine.py's check reads these five and asks only that each is finite and positive.
CHECK_ROWS = ("household_net_income", "income_tax", "snap", "ssi", "social_security")
ROWS = CHECK_ROWS + (
    "household_net_income_including_health_benefits", "state_income_tax", "eitc", "ctc",
    "refundable_ctc", "medicaid", "chip", "aca_ptc", "assigned_aca_ptc", "medicare_cost",
    "part_d_lis", "wic", "tanf", "unemployment_compensation", "adjusted_gross_income",
    "taxable_income", "spm_unit_net_income", "spm_unit_spm_expenses", "spm_unit_benefits",
    "spm_unit_taxes", "spm_unit_health_insurance_premiums", "housing_assistance",
    "child_care_subsidies", "free_school_meals",
)
PEOPLE = ("medicaid_enrolled", "person_in_poverty")
CODE = ("scripts/measure_move.py", "scripts/measure.py", "scripts/rules.py",
        *(f"envs/{label}{end}" for label in EXPECTED for end in (".txt", ".lock.txt")))


def children(system, name: str, period: int) -> list[str]:
    """The variables a sum variable adds and subtracts, from its own declaration."""
    variable = system.variables.get(name)
    if variable is None:
        return []
    found: list[str] = []
    if name == "household_benefits":
        return list(system.parameters(f"{period}-01-01").gov.household.household_benefits)
    for part in (getattr(variable, "adds", None), getattr(variable, "subtracts", None)):
        if isinstance(part, str):
            node = system.parameters(f"{period}-01-01")
            for key in part.split("."):
                node = getattr(node, key)
            part = list(node)
        found += [x for x in (part or []) if x in system.variables]
    return found


def tree(system, period: int) -> list[str]:
    """Names three levels under household net income and its health-inclusive form."""
    names, level = [], ["household_net_income", "household_net_income_including_health_benefits"]
    for _ in range(4):
        level = [c for n in level for c in children(system, n, period)]
        names += level
    return list(dict.fromkeys(names))


def rows(sim, period: int, wanted) -> list[dict]:
    import numpy as np

    out = []
    for name in wanted:
        variable = sim.tax_benefit_system.variables.get(name)
        if variable is None:
            out.append({"variable": name, "absent": True})
            continue
        try:
            series = sim.calculate(name, period)
            values = np.asarray(series.values, dtype=float)
            weights = np.asarray(series.weights, dtype=float)
            row = {"variable": name, "entity": variable.entity.key,
                   "total": float(values @ weights),
                   "weighted_nonzero": float(weights[values != 0].sum())}
            if not all(math.isfinite(row[k]) for k in ("total", "weighted_nonzero")):
                row = {"variable": name, "error": "not finite"}
        except Exception as exc:  # name the failure's type only: no record values in public logs
            row = {"variable": name, "error": type(exc).__name__}
        print(json.dumps(row), flush=True)
        out.append(row)
    return out


def dependents(sim, period: int) -> dict:
    """Who pays ``dependent_income_tax``: grouped totals only, no group under 30 records."""
    import numpy as np

    def person(name):
        return np.asarray(sim.calculate(name, period, map_to="person").values, dtype=float)

    tax_series = sim.calculate("dependent_income_tax", period)
    weight = np.asarray(tax_series.weights, dtype=float)
    tax = np.asarray(tax_series.values, dtype=float)
    dependent = person("is_tax_unit_dependent") > 0
    agi, age = person("dependent_adjusted_gross_income"), person("age")
    wages, student = person("employment_income"), person("is_full_time_student") > 0
    own_unit_agi = person("adjusted_gross_income")
    # IRC 152(d)(1)(B): a dependent who is not a qualifying child must have gross
    # income under the exemption amount (about $5,000). Qualifying children are
    # under 19, or under 24 and full-time students (152(c)(3)), or disabled.
    child_age = (age < 19) | ((age < 24) & student)
    over_limit = ~child_age & (agi > 6_000)

    def cell(mask):
        n = int(mask.sum())
        if n < 30:
            return {"records": "under 30"}
        return {"records": n, "people": float(weight[mask].sum()),
                "agi": float((agi * weight)[mask].sum()), "wages": float((wages * weight)[mask].sum()),
                "tax": float((tax * weight)[mask].sum())}

    ages = [(0, 14), (14, 19), (19, 24), (24, 35), (35, 50), (50, 65), (65, 200)]
    incomes = [(-1e12, 1), (1, 6e3), (6e3, 2e4), (2e4, 5e4), (5e4, 1e5), (1e5, 2.5e5), (2.5e5, 1e12)]
    tables = {
        "all_dependents": cell(dependent), "paying": cell(dependent & (tax > 0)),
        "over_the_relative_income_test": cell(dependent & over_limit),
        "over_the_relative_income_test_paying": cell(dependent & over_limit & (tax > 0)),
        "by_age": {f"{a}-{b - 1}": cell(dependent & (age >= a) & (age < b)) for a, b in ages},
        "by_own_agi": {f"{a:g} to {b:g}": cell(dependent & (agi >= a) & (agi < b)) for a, b in incomes},
        "own_agi_above_claimants": cell(dependent & (agi > own_unit_agi) & (agi > 6_000)),
    }
    print(json.dumps(tables, indent=2), flush=True)
    return tables


INCOMES = ("employment_income", "self_employment_income", "partnership_income",
           "partnership_s_corp_income", "long_term_capital_gains", "short_term_capital_gains",
           "qualified_dividend_income", "non_qualified_dividend_income", "taxable_interest_income",
           "rental_income", "taxable_private_pension_income", "social_security",
           "unemployment_compensation", "farm_income", "estate_income")


def halves(sim, period: int, source: Path) -> dict:
    """Dependents' income and tax by the file's support clone (0 survey, 1 tax detail).

    Grouped totals only. The ten largest payers are reported as one share.
    """
    import numpy as np
    import pandas as pd

    table = pd.read_hdf(source, key="person")
    clones = [c for c in table.columns if c.endswith("support_clone_index")]
    if "person_support_clone_index" not in table.columns:
        raise SystemExit(f"no person clone marker; found {clones}")
    marker = pd.Series(table["person_support_clone_index"].to_numpy(), index=table["person_id"].to_numpy())
    if marker.index.has_duplicates:
        raise SystemExit("person ids repeat")
    ids = np.asarray(sim.populations["person"].ids)
    clone = marker.reindex(ids).to_numpy()
    if pd.isna(clone).any():
        raise SystemExit("a person in the simulation is not in the file")

    variables = sim.tax_benefit_system.variables
    weight = np.asarray(sim.calculate("is_tax_unit_dependent", period).weights, dtype=float)

    def person(name):
        return np.asarray(sim.calculate(name, period).values, dtype=float)

    dependent, age = person("is_tax_unit_dependent") > 0, person("age")
    agi = person("dependent_adjusted_gross_income")
    tax = person("dependent_income_tax") if "dependent_income_tax" in variables else None
    # The model's own list: every source its dependent AGI reads, netted as it nets them.
    from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
        DEPENDENT_GROSS_INCOME_SOURCE_OVERRIDES as OVERRIDES)
    from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import (
        BUSINESS_LOSS_SOURCES)
    income, raw, skipped = {}, {}, []
    for source_name in sim.tax_benefit_system.parameters(f"{period}-01-01").gov.irs.gross_income.sources:
        for name in OVERRIDES.get(source_name, [source_name]):
            if name not in variables or variables[name].entity.key != "person":
                skipped.append(name)
                continue
            value = person(name)
            raw[name] = value
            # Losses count for business income and capital gains, and nowhere else.
            income[name] = value if name in BUSINESS_LOSS_SOURCES else np.maximum(value, 0)
    if "capital_gains" in variables:
        income["capital_gains"] = raw["capital_gains"] = person("capital_gains")
    income["dependent_taxable_social_security"] = person("dependent_taxable_social_security")

    def cell(mask):
        n = int(mask.sum())
        if n < 30:
            return {"records": "under 30"}
        return {"records": n, "people": float(weight[mask].sum()),
                "agi": float((agi * weight)[mask].sum()), "wages": float((wages * weight)[mask].sum()),
                "tax": float((tax * weight)[mask].sum())}

    ages = [(0, 14), (14, 19), (19, 24), (24, 35), (35, 50), (50, 65), (65, 200)]
    incomes = [(-1e12, 1), (1, 6e3), (6e3, 2e4), (2e4, 5e4), (5e4, 1e5), (1e5, 2.5e5), (2.5e5, 1e12)]
    tables = {
        "all_dependents": cell(dependent), "paying": cell(dependent & (tax > 0)),
        "over_the_relative_income_test": cell(dependent & over_limit),
        "over_the_relative_income_test_paying": cell(dependent & over_limit & (tax > 0)),
        "by_age": {f"{a}-{b - 1}": cell(dependent & (age >= a) & (age < b)) for a, b in ages},
        "by_own_agi": {f"{a:g} to {b:g}": cell(dependent & (agi >= a) & (agi < b)) for a, b in incomes},
        "own_agi_above_claimants": cell(dependent & (agi > own_unit_agi) & (agi > 6_000)),
    }
    print(json.dumps(tables, indent=2), flush=True)
    return tables


INCOMES = ("employment_income", "self_employment_income", "partnership_income",
           "partnership_s_corp_income", "long_term_capital_gains", "short_term_capital_gains",
           "qualified_dividend_income", "non_qualified_dividend_income", "taxable_interest_income",
           "rental_income", "taxable_private_pension_income", "social_security",
           "unemployment_compensation", "farm_income", "estate_income")


def halves(sim, period: int, source: Path) -> dict:
    """Dependents' income and tax by the file's support clone (0 survey, 1 tax detail).

    Grouped totals only. The ten largest payers are reported as one share.
    """
    import numpy as np
    import pandas as pd

    table = pd.read_hdf(source, key="person")
    clones = [c for c in table.columns if c.endswith("support_clone_index")]
    if "person_support_clone_index" not in table.columns:
        raise SystemExit(f"no person clone marker; found {clones}")
    marker = pd.Series(table["person_support_clone_index"].to_numpy(), index=table["person_id"].to_numpy())
    if marker.index.has_duplicates:
        raise SystemExit("person ids repeat")
    ids = np.asarray(sim.populations["person"].ids)
    clone = marker.reindex(ids).to_numpy()
    if pd.isna(clone).any():
        raise SystemExit("a person in the simulation is not in the file")

    variables = sim.tax_benefit_system.variables
    weight = np.asarray(sim.calculate("is_tax_unit_dependent", period).weights, dtype=float)

    def person(name):
        return np.asarray(sim.calculate(name, period).values, dtype=float)

    dependent, age = person("is_tax_unit_dependent") > 0, person("age")
    agi = person("dependent_adjusted_gross_income")
    tax = person("dependent_income_tax") if "dependent_income_tax" in variables else None
    income = {name: person(name) for name in INCOMES
              if name in variables and variables[name].entity.key == "person"}

    def cell(mask):
        n = int(mask.sum())
        if n < 30:
            return {"records": "under 30"}
        out = {"records": n, "people": float(weight[mask].sum()), "agi": float((agi * weight)[mask].sum()),
               "income": {k: float((v * weight)[mask].sum()) for k, v in income.items()}}
        out["signed"] = {k: {"gains": float((np.maximum(v, 0) * weight)[mask].sum()),
                             "losses": float((np.minimum(v, 0) * weight)[mask].sum())}
                         for k, v in raw.items()}
        out["listed_income"] = sum(out["income"].values())
        out["agi_not_explained"] = out["agi"] - out["listed_income"]
        if tax is not None:
            t = (tax * weight)[mask]
            paying = mask & (tax > 0)
            out |= {"tax": float(t.sum()), "paying_records": int(paying.sum()),
                    "paying_people": float(weight[paying].sum())}
            if t.sum() > 0:
                out["share_of_tax_from_ten_largest"] = float(np.sort(t)[-10:].sum() / t.sum())
        return out

    groups = {"all": dependent}
    for value in sorted(set(clone.tolist())):
        half = dependent & (clone == value)
        groups[f"clone {value:g}"] = half
        groups[f"clone {value:g}, under 19"] = half & (age < 19)
        groups[f"clone {value:g}, 19 to 23"] = half & (age >= 19) & (age < 24)
        groups[f"clone {value:g}, 24 and over"] = half & (age >= 24)
        groups[f"clone {value:g}, own AGI over $100,000"] = half & (agi > 1e5)
    out = {name: cell(mask) for name, mask in groups.items()}
    out["sources_not_read"] = skipped
    print(json.dumps(out, indent=2), flush=True)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", choices=EXPECTED, required=True)
    parser.add_argument("--part", choices=("2024", "2026", "sample", "replay", "dependents", "halves"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    path = args.out / f"{args.part}.json"
    if path.exists():
        raise SystemExit(f"refusing to overwrite {path}")
    args.out.mkdir(parents=True, exist_ok=True)

    import numpy as np
    import policyengine as pe

    started = time.monotonic()
    period = 2024 if args.part == "2024" else 2026
    selected = {}
    if args.part in ("sample", "replay"):
        import pandas as pd
        from policyengine.core.scoping_strategy import RowFilterStrategy
        from policyengine.provenance.compatibility_probe import household_ids_sha256, sample_household_ids
        from policyengine.provenance.dataset_materialization import materialize_dataset

        source = materialize_dataset("us")
        ids = sample_household_ids(pd.read_hdf(source.path, key="household")["household_id"], 2000)
        selected = {"households": len(ids), "household_ids_sha256": household_ids_sha256(ids)}
        sim = pe.us.managed_microsimulation(
            scoping_strategy=RowFilterStrategy(variable_name="household_id", variable_value=ids))
    else:
        sim = pe.us.managed_microsimulation()
    bundle = sim.policyengine_bundle
    source = Path(bundle["runtime_dataset_source"])
    stamp = {
        "label": args.label, "part": args.part, "period": period,
        "packages": {**measure.package_versions(), "policyengine": metadata.version("policyengine")},
        "python": platform.python_version(),
        "dataset": {"build": bundle["certified_data_build_id"], "file": source.name,
                    "revision": bundle["runtime_dataset_revision"], "sha256": measure.sha256_of(source)},
        "sample": selected, "run": run_identity(os.environ), "code_sha256": file_hashes(ROOT, CODE),
    }
    if stamp["dataset"]["sha256"] != DATA.get(args.label, SHA256) or stamp["packages"]["policyengine-us"] != EXPECTED[args.label]:
        raise SystemExit("wrong data or model for this label")
    print(json.dumps(stamp, indent=2), flush=True)
    system = sim.tax_benefit_system
    if args.part == "halves":
        payload = {**stamp, "halves": halves(sim, period, source),
                   "seconds": round(time.monotonic() - started, 1),
                   "computed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        path.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n")
        return
    if args.part == "dependents":
        payload = {**stamp, "tables": dependents(sim, period),
                   "seconds": round(time.monotonic() - started, 1),
                   "computed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        path.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n")
        return
    if args.part == "replay":
        people = sim.populations["person"].count
        for month in range(1, 13):
            sim.set_input("takes_up_wic_if_eligible", f"{period}-{month:02d}", np.ones(people, dtype=bool))
        wanted = [*CHECK_ROWS, "wic"]
    else:
        wanted = list(dict.fromkeys([*ROWS, *PEOPLE, *tree(system, period)]))
    payload = {**stamp, "rows": rows(sim, period, wanted), "seconds": round(time.monotonic() - started, 1),
               "computed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    path.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
