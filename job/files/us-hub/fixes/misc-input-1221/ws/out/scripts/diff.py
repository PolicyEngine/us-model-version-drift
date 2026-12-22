"""Random filers, fixed seed: compare the tree in repo/ with main's results.

Run once on main (the new input does not exist): saves every computed variable.
Run on the changed tree: checks that results equal main's with the new input
absent and with it zero, then moves dollars from
unreimbursed_business_employee_expenses to the new input and lists what changes.
"""

import os
import sys
import time

import numpy as np

from policyengine_us import Simulation
from policyengine_us.system import system

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "diff")
os.makedirs(OUT, exist_ok=True)
NEW = "other_limited_miscellaneous_deductions"
OLD = "unreimbursed_business_employee_expenses"
PATCHED = NEW in system.variables
YEARS = [int(y) for y in os.environ.get("DIFF_YEARS", "2017,2018,2024,2026").split(",")]
MAIN_STATES = ["AL", "CA", "NY", "AR", "WI", "HI", "IA", "MT", "NC", "PA"]
OTHER_STATES = ["MN", "MS", "MO", "VA", "OR"]
SEED = 1221
TARGETS = [
    "total_misc_deductions",
    "misc_deduction",
    "itemized_taxable_income_deductions",
    "alternative_minimum_tax",
    "income_tax",
    "al_misc_deduction",
    "al_income_tax",
    "ca_misc_deduction",
    "ca_amti_adjustments",
    "ca_income_tax",
    "ca_liheap_countable_earned_income",
    "ca_liheap_countable_income",
    "ny_misc_deduction",
    "ny_income_tax",
    "ar_misc_deduction_joint",
    "ar_misc_deduction_indiv",
    "ar_income_tax",
    "wi_itemized_deduction_credit_section_68_reduction",
    "wi_income_tax",
    "hi_misc_deduction",
    "hi_income_tax",
    "ia_itemized_deductions_pre_limitation",
    "ia_income_tax",
    "mt_misc_deductions_subject_to_floor_joint",
    "mt_misc_deductions_subject_to_floor_indiv",
    "mt_income_tax",
    "nc_claim_of_right_deduction",
    "nc_income_tax",
    "pa_unreimbursed_employee_business_expenses",
    "pa_total_taxable_income",
    "pa_income_tax",
    "mn_amt",
    "state_income_tax",
    "household_net_income",
]


def filers():
    rng = np.random.default_rng(SEED)
    states = MAIN_STATES * 24 + OTHER_STATES * 6
    out = []
    for i, state in enumerate(states):
        kind = rng.choice(["single", "hoh", "joint", "joint_kids"])
        n_kids = int(rng.integers(1, 3)) if kind in ("hoh", "joint_kids") else 0

        def some(low, high, p):
            return float(rng.integers(low, high + 1)) if rng.random() < p else 0.0

        def adult():
            wages = float(np.round(np.exp(rng.uniform(np.log(8_000), np.log(1_500_000)))))
            expenses = some(1, max(int(wages * 0.25), 2), 0.75)
            if rng.random() < 0.08:
                expenses = wages + some(1, 5_000, 1)
            return {
                "age": int(rng.integers(20, 85)),
                "employment_income": wages if rng.random() < 0.9 else 0.0,
                OLD: expenses,
                "tax_preparation_fees": some(1, 1_500, 0.5),
                "taxable_interest_income": some(1, 40_000, 0.4),
                "long_term_capital_gains": some(1, 60_000, 0.3),
                "taxable_private_pension_income": some(1, 40_000, 0.2),
                "claim_of_right_repayment": some(1, 3_000, 0.25),
                "real_estate_taxes": some(1, 20_000, 0.6),
                "home_mortgage_interest": some(1, 25_000, 0.5),
                "charitable_cash_donations": some(1, 15_000, 0.6),
                "other_medical_expenses": some(1, 12_000, 0.4),
                "investment_expenses": some(1, 2_000, 0.1),
            }

        kids = [
            {
                "age": int(rng.integers(1, 22)),
                "employment_income": some(1, 6_000, 0.2),
                OLD: some(1, 1_000, 0.2),
            }
            for _ in range(n_kids)
        ]
        out.append(
            {
                "state": str(state),
                "adults": [adult() for _ in range(2 if "joint" in kind else 1)],
                "kids": kids,
            }
        )
    return out


def situation(units, year, new=None):
    """new: None (absent), "zero", "dollar" or "all" (moved from OLD)."""
    people, tax, spm, fam, hh, mar = {}, {}, {}, {}, {}, {}
    for i, unit in enumerate(units):
        names = []
        for j, person in enumerate(unit["adults"] + unit["kids"]):
            name = f"p{i}_{j}"
            adult = j < len(unit["adults"])
            values = dict(person)
            for key in ("long_term_capital_gains",):
                values.setdefault(key, 0.0)
            if new is not None:
                moved = {
                    "zero": 0.0,
                    "dollar": min(values[OLD], 1.0),
                    "all": values[OLD],
                }[new]
                values[OLD] -= moved
                values[NEW] = moved
            values["is_tax_unit_head"] = j == 0
            values["is_tax_unit_spouse"] = adult and j == 1
            values["is_tax_unit_dependent"] = not adult
            people[name] = {k: {year: v} for k, v in values.items()}
            names.append(name)
        n = len(unit["adults"])
        tax[f"t{i}"] = {"members": names}
        spm[f"s{i}"] = {"members": names}
        fam[f"f{i}"] = {"members": names}
        hh[f"h{i}"] = {"members": names, "state_code": {year: unit["state"]}}
        mar[f"m{i}"] = {"members": names[:n]}
        for j in range(n, len(names)):
            mar[f"m{i}_{j}"] = {"members": [names[j]]}
    return {
        "people": people,
        "tax_units": tax,
        "spm_units": spm,
        "families": fam,
        "households": hh,
        "marital_units": mar,
    }


def run(units, year, new=None):
    start = time.time()
    sim = Simulation(situation=situation(units, year, new))
    failed = {}
    for name in TARGETS:
        try:
            sim.calculate(name, year)
        except Exception as error:  # noqa: BLE001 - recorded, not hidden
            failed[name] = f"{type(error).__name__}: {error}"[:160]
    values = {}
    for name in system.variables:
        holder = sim.get_holder(name)
        for known in holder.get_known_periods():
            array = holder.get_array(known)
            if array is not None:
                array = np.asarray(array)
                if array.dtype.kind in "biuf":
                    values[f"{name}@{known}"] = array
    print(
        f"{year} {new}: {len(values)} arrays, {time.time() - start:.0f}s, "
        f"failed {failed}",
        flush=True,
    )
    state_index = {
        "person": [
            u["state"] for u in units for _ in range(len(u["adults"]) + len(u["kids"]))
        ],
    }
    return values, failed, state_index


def differing(a, b):
    keys = set(a) & set(b)
    out = {}
    for key in keys:
        if a[key].shape != b[key].shape or not np.array_equal(
            a[key], b[key], equal_nan=a[key].dtype.kind == "f"
        ):
            out[key] = (a[key], b[key])
    return out


def states_of(units, key, size):
    """State of each row of an array, by its variable's entity."""
    entity = system.variables[key.split("@")[0]].entity.key
    if entity == "person":
        return np.array(
            [u["state"] for u in units for _ in u["adults"] + u["kids"]]
        )
    if entity == "marital_unit":
        return np.array(
            [u["state"] for u in units for _ in range(1 + len(u["kids"]))]
        )
    assert size == len(units), (key, entity, size)
    return np.array([u["state"] for u in units])


def main():
    units = filers()
    people = sum(len(u["adults"]) + len(u["kids"]) for u in units)
    print(f"tree {'changed' if PATCHED else 'main'}; {len(units)} filers, {people} people")
    problems = 0
    for year in YEARS:
        path = os.path.join(OUT, f"main_{year}.npz")
        base, failed, _ = run(units, year)
        if not PATCHED:
            np.savez_compressed(path, **base)
            continue
        saved = dict(np.load(path))
        only = sorted(set(base) ^ set(saved))
        diff = differing(saved, base)
        print(f"  absent vs main: {len(diff)} of {len(set(base) & set(saved))} arrays differ; only in one: {only}")
        problems += len(diff)
        zero, _, _ = run(units, year, "zero")
        diff = differing(saved, zero)
        print(f"  zero vs main: {len(diff)} arrays differ")
        problems += len(diff)
        for move in ("dollar", "all"):
            moved, _, _ = run(units, year, move)
            diff = differing(base, moved)
            by_state = {}
            for key, (a, b) in diff.items():
                name = key.split("@")[0]
                if name in (OLD, NEW):
                    continue
                where_changed = states_of(units, key, len(a))[np.asarray(a != b)]
                for state in np.unique(where_changed):
                    by_state.setdefault(str(state), set()).add(name)
            for state in sorted(by_state):
                names = sorted(by_state[state])
                print(f"  moved {move}: {state}: {len(names)} variables: {names[:60]}")
            clean = [s for s in MAIN_STATES + OTHER_STATES if s not in by_state]
            print(f"  moved {move}: nothing changes in {clean}")
            unexpected = set(by_state) - {"PA", "CA"}
            problems += len(unexpected)
            federal = [
                n
                for n in ("total_misc_deductions", "misc_deduction", "income_tax",
                          "alternative_minimum_tax", "itemized_taxable_income_deductions",
                          "ca_income_tax", "ca_misc_deduction", "al_income_tax")
                if any(k.split("@")[0] == n for k in diff)
            ]
            print(f"  moved {move}: federal or total readers that change: {federal}")
            problems += len(federal)
            # Pennsylvania: every filer whose deductible amount falls pays more.
            rows = np.array([u["state"] == "PA" for u in units])
            key = f"pa_income_tax@{year}"
            if key in base:
                d = (moved[key] - base[key])[rows]
                print(f"  moved {move}: PA tax rises for {(d > 0).sum()} of {rows.sum()} filers, falls for {(d < 0).sum()}, sum {d.sum():.2f}")
            key = f"ca_liheap_countable_earned_income@{year}"
            if key in base:
                ps = states_of(units, key, len(base[key])) == "CA"
                d = (moved[key] - base[key])[ps]
                old_all = base[f"{OLD}@{year}"][ps]
                adult = base[f"age@{year}"][ps] >= 18
                want = np.where(adult, np.minimum(old_all, 1) if move == "dollar" else old_all, 0)
                ok = np.allclose(d, want, atol=0.07)
                print(f"  moved {move}: CA LIHEAP earned income rises for {(d > 0).sum()} of {ps.sum()} people, by the moved amount: {ok}")
                problems += not ok
            # How many filers exercise each reader.
            if move == "all":
                for name in TARGETS:
                    k = f"{name}@{year}"
                    if k in moved and k.split("@")[0].endswith(("misc_deduction", "misc_deductions", "_joint", "_indiv", "68_reduction", "pre_limitation", "right_deduction", "business_expenses")):
                        print(f"    {name}: positive for {(moved[k] > 0).sum()}")
    print("PROBLEMS", problems)
    sys.exit(1 if problems else 0)


main()
