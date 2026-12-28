"""vt_calc.py <core folder> <tree> <out.json> <plain|pairs|defaults|single|duo> <here>: the model's Reach Up grant for the made-up homes.

plain: homes with the same kinds of entries share a run. pairs: the same with another household before each home. defaults: the website's defaults stored for the year.
single: each home alone. duo: one other household before it, each of five kinds. Homes that enter different calculated variables, or the parent share in different ways, never share a run in plain.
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
FILL = {"child_support_received": 0, "taxable_pension_income": 0, "taxable_interest_income": 0, "bank_account_assets": 0, "is_full_time_college_student": False}
READ = ("tanf", "snap", "household_net_income", "head_start_qualifying_months")


def known(name):
    return name in SYSTEM.variables


def calculated(name):
    v = SYSTEM.variables[name]
    return bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))


def key(h):
    names = {n for p in h["people"].values() for n in p if known(n) and calculated(n)}
    for name, given in K.entry(h, known).items():
        names.add(name + " " + ",".join(sorted(given)))
    return (h["year"], tuple(sorted(names)))


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        year, tag = str(h["year"]), f"h{n}_"
        for name, p in h["people"].items():
            values = {var: {year: value} for var, value in p.items() if known(var)}
            if mode == "defaults":
                for var, value in FILL.items():
                    if known(var) and not calculated(var):
                        values.setdefault(var, {year: value})
            s["people"][tag + name] = values
        everyone = [tag + p for p in h["people"]]
        for unit in ("families", "tax_units"):
            s[unit][tag] = {"members": everyone}
        s["households"][tag] = {"members": everyone, "state_code": {year: h["state"]}, "county": {year: f"{h['place']}_COUNTY_{h['state']}"}}
        s["spm_units"][tag] = {"members": everyone, **K.entry(h, known)}
        if mode == "defaults" and known(K.NEW):
            s["spm_units"][tag].setdefault(K.NEW, {year: "NOT_STATED"})
        adults = [tag + p for p in h["people"] if p.startswith("adult")]
        s["marital_units"][tag] = {"members": adults}
        for p in everyone:
            if p not in adults:
                s["marital_units"][p] = {"members": [p]}
    return s


def run(homes, take):
    """For each home in `take`: the year's grant, then TANF paid, SNAP, net income and Head Start months, or the error that stopped the run."""
    try:
        sim, year = Simulation(situation=situation(homes)), homes[0]["year"]
        values = [sum(np.asarray(sim.calculate("vt_reach_up", f"{year}-{m:02d}")).astype(np.float64) for m in range(1, 13))]
        values += [np.asarray(sim.calculate(v, year, map_to="spm_unit")) for v in READ]
    except Exception as error:  # a stop is a result here
        return [[f"STOP {type(error).__name__}: {str(error)[:160]}"] * (len(READ) + 1)] * len(take)
    assert all(len(v) == len(homes) for v in values), [len(v) for v in values]
    return [[round(float(v[i]), 2) for v in values] for i in take]


homes = K.all_homes()
found, count = {}, 0
if mode in ("single", "duo"):
    rest = [h for h in homes if h["kind"] in ("random", "near")]
    homes = [h for h in homes if h["kind"] not in ("random", "near")] + rest[:800:40] + rest[800::8]
    for n, h in enumerate(homes):
        if mode == "single":
            found[h["id"]] = run([h], [0])[0]
        else:
            others = K.neighbours(h["year"])
            use = others if n < 12 else [others[n % 5], others[(n + 2) % 5]]
            found[h["id"]] = {o["kind"]: run([o, h], [1])[0][0] for o in use}
        count += 1
else:
    groups = collections.defaultdict(list)
    for h in homes:
        groups[key(h)].append(h)
    for k in sorted(groups):
        batch, take = groups[k], range(len(groups[k]))
        if mode == "pairs":
            others = K.neighbours(k[0])
            batch = [x for i, h in enumerate(groups[k]) for x in (others[i % 5], h)]
            take = range(1, len(batch), 2)
        for h, value in zip(groups[k], run(batch, take), strict=True):
            found[h["id"]] = value
        count += 1
json.dump(found, open(out, "w"))
print(mode, len(homes), "homes in", count, "runs", flush=True)
