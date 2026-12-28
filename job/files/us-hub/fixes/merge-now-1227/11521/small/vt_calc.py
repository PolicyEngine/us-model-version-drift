"""vt_calc.py <core folder> <tree> <out.json> <mode> <here>: the model's yearly Vermont child care aid for the made-up homes.

plain: homes with the same kinds of entries share a run. beside: the same with a household that enters is_parent before each home. pairs: the same with another household of four kinds before each.
defaults: everybody has every blank entry stored at its default for the year. single: each home alone. duo: exactly two households, one that enters is_parent and the home. mix: entries by the month and by the year in one run.
Homes that enter different calculated variables, or the same variable by the month and by the year, never share a run in the first four, because one entry of a calculated variable empties it for every other home.
"""

import collections
import json
import sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import vt_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
S = K.S
FILL = {"own_children_in_household": 0, "parent_1_id": 0, "parent_2_id": 0, "vt_ccfap_primary_caretaker_status": "UNSPECIFIED", "child_support_expense": 0, "social_security_retirement": 0, "self_employment_income_before_lsr": 0, "employment_income_before_lsr": 0}
FILL |= {S + n: 0 for n in ("verified_monthly", "paid_weekly", "paid_biweekly", "paid_semimonthly", "paid_monthly", "history_total", "history_months")}
IDS = ("person_id", "parent_1_id", "parent_2_id")
OUTPUT = "vt_child_care_subsidies"


def known(name):
    return name in SYSTEM.variables


def calculated(name):
    v = SYSTEM.variables[name]
    return bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))


def form(value):
    return "/".join(sorted({"year" if len(k) == 4 else "month" for k in value})) if isinstance(value, dict) else ""


def key(h):
    names = {f"{name} {form(value)}".strip() for p in h["people"].values() for name, value in p.items() if known(name) and (calculated(name) or isinstance(value, dict))}
    return (h["year"], tuple(sorted(names)))


def situation(homes, fill=False):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    by_month = {name for h in homes for p in h["people"].values() for name, value in p.items() if form(value) == "month"}
    for n, h in enumerate(homes):
        year, tag = str(h["year"]), f"h{n}_"
        for name, p in h["people"].items():
            p = {var: 100 * (n + 1) + v if var in IDS else v for var, v in p.items() if known(var)}
            values = {var: v if isinstance(v, dict) else {year: v} for var, v in p.items()}
            if fill:
                for var, value in FILL.items():
                    if known(var):
                        values.setdefault(var, K.every(year, value) if var in by_month else {year: value})
            s["people"][tag + name] = values
        everyone = [tag + p for p in h["people"]]
        for unit in ("families", "tax_units", "spm_units"):
            s[unit][tag] = {"members": everyone}
        s["households"][tag] = {"members": everyone, "state_code": {year: "VT"}}
        couple = [tag + p for p in h["couple"]]
        s["marital_units"][tag] = {"members": couple}
        for p in everyone:
            if p not in couple:
                s["marital_units"][p] = {"members": [p]}
    return s


def run(homes, take, fill=False):
    """The yearly amount of each home in `take` (positions), or the error that stopped the run."""
    try:
        values = np.asarray(Simulation(situation=situation(homes, fill)).calculate(OUTPUT, homes[0]["year"]))
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:160]}"] * len(take)
    assert len(values) == len(homes)
    return [round(float(values[i]), 2) for i in take]


homes = K.all_homes()
found, count = {}, 0
like = lambda h: h["support"][0] if h["support"] else None  # noqa: E731
if mode == "mix":
    P = lambda s: dict(role="parent", age=34, wages=51000, support=s)  # noqa: E731
    kids = [dict(role="child", age=1, care=("center", "full")), dict(role="child", age=8)]
    pay = lambda how, amount, entered, months=None: K.home(f"{how} by the {entered}", 2026, [P(dict(how=how, amount=amount, entered=entered, months=months))], kids)  # noqa: E731
    for how, amount, months in (("weekly", 100, None), ("history", 5160, 12), ("verified", 430, None), ("monthly", 430, None)):
        by_month, by_year = pay(how, amount, "month", months), pay(how, amount, "year", months)
        april = pay(how, amount, "month", months)
        for p in april["people"].values():
            for name, value in list(p.items()):
                if isinstance(value, dict):
                    p[name] = {"2026-04": value["2026-04"]}
        print(how, "| by the month alone", run([by_month], [0]), "| by the year alone", run([by_year], [0]), "| April alone", run([april], [0]), "| month and year together", run([by_month, by_year], [0, 1]), "| April and year together", run([april, by_year], [0, 1]), flush=True)
elif mode in ("single", "duo"):
    homes = [h for h in homes if h["kind"] not in ("ordinary", "of the repairs")] + [h for h in homes if h["kind"] in ("ordinary", "of the repairs")][::28]
    for h in homes:
        found[h["id"]] = run([h], [0])[0] if mode == "single" else run([K.neighbour(h["year"], "is_parent", None), h], [1])[0]
        count += 1
else:
    groups = collections.defaultdict(list)
    for h in homes:
        groups[key(h)].append(h)
    for k in sorted(groups):
        batch, take = groups[k], range(len(groups[k]))
        if mode in ("beside", "pairs"):
            batch = [x for i, h in enumerate(groups[k]) for x in (K.neighbour(h["year"], "is_parent" if mode == "beside" else i % 4 if like(h) or not any(like(g) for g in groups[k]) else i % 3, like(h)), h)]
            take = range(1, len(batch), 2)
        for h, value in zip(groups[k], run(batch, take, mode == "defaults"), strict=True):
            found[h["id"]] = value
        count += 1
        if mode == "plain":
            print(len(groups[k]), k, flush=True)
json.dump(found, open(out, "w"))
print(mode, len(homes), "homes in", count, "runs", flush=True)
