"""va_calc.py <core folder> <tree> <out.json> <plain|pairs|defaults|single|duo> <here>: the model's Virginia child care payment for the made-up homes.

plain: homes with the same kinds of entries share a run. pairs: the same with another household before each home. defaults: the website's defaults stored for the year.
single: each home alone. duo: one other household before it, each of four kinds. Homes that enter different calculated variables never share a run in plain.
"""

import collections
import json
import sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import va_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
FILL = {"va_ccsp_reimbursable_days": -1, "va_ccsp_provider_county": "UNKNOWN", "va_ccsp_child_aged_out_during_certification": False, "va_ccsp_family_role": "NOT_STATED",
        "childcare_attending_days_per_month": 0, "childcare_hours_per_day": 0, "va_ccsp_provider_type": "CENTER"}
READ = ("va_child_care_subsidies", "snap", "household_net_income")[: 1 if mode == "duo" else 3]


def known(name):
    return name in SYSTEM.variables


def calculated(name):
    v = SYSTEM.variables[name]
    return bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))


def key(h):
    names = set()
    for p in [*h["people"].values(), h["spm"]]:
        for name, value in p.items():
            if known(name) and (calculated(name) or isinstance(value, dict)):
                names.add(name + (" " + ",".join(sorted(k[5:] or "year" for k in value)) if isinstance(value, dict) else ""))
    return (h["year"], tuple(sorted(names)))


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        year, tag = str(h["year"]), f"h{n}_"
        spread = lambda p: {var: value if isinstance(value, dict) else {year: value} for var, value in p.items() if known(var)}  # noqa: B023, E731
        for name, p in h["people"].items():
            values = spread(p)
            if mode == "defaults":
                for var, value in FILL.items():
                    values.setdefault(var, {year: value})
            s["people"][tag + name] = values
        everyone = [tag + p for p in h["people"]]
        s["families"][tag] = {"members": everyone}
        for unit, members in h["units"].items():
            s["tax_units"][tag + unit] = {"members": [tag + p for p in members]}
        s["households"][tag] = {"members": everyone, "state_code": {year: h.get("state", "VA")}, "county": {year: h["place"]}}
        s["spm_units"][tag] = {"members": everyone, **spread(h["spm"])}
        adults = [tag + p for p in h["people"] if p.startswith("adult")]
        s["marital_units"][tag] = {"members": adults}
        for p in everyone:
            if p not in adults:
                s["marital_units"][p] = {"members": [p]}
    return s


def run(homes, take):
    """For each home in `take`: the year's payment, SNAP and net income, or the error that stopped the run."""
    try:
        sim, year = Simulation(situation=situation(homes)), homes[0]["year"]
        values = [np.asarray(sim.calculate(v, year)) for v in READ]
        # Virginia's payment itself, summed over its months, for a check on the yearly variable
        months = sum(np.asarray(sim.calculate("va_ccsp", f"{year}-{m:02d}")).astype(np.float64) for m in range(1, 13))
    except Exception as error:  # a stop is a result here
        return [[f"STOP {type(error).__name__}: {str(error)[:160]}"] * len(READ)] * len(take)
    assert all(len(v) == len(homes) for v in values), [len(v) for v in values]
    assert np.allclose(values[0], months, atol=0.05), "the year isn't the sum of its months"
    return [[round(float(v[i]), 2) for v in values] for i in take]


homes = K.all_homes()
found, count = {}, 0
if mode in ("single", "duo"):
    homes = [h for h in homes if h["kind"] != "random"] + [h for h in homes if h["kind"] == "random"][::25]
    for h in homes:
        if mode == "single":
            found[h["id"]] = run([h], [0])[0]
        else:
            others = K.neighbours(h["year"])
            use = others if h["kind"] != "random" else [others[h["id"] // 25 % 4]]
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
            batch = [x for i, h in enumerate(groups[k]) for x in (others[i % 4], h)]
            take = range(1, len(batch), 2)
        for h, value in zip(groups[k], run(batch, take), strict=True):
            found[h["id"]] = value
        count += 1
        if mode == "plain":
            print(len(groups[k]), k, flush=True)
json.dump(found, open(out, "w"))
print(mode, len(homes), "homes in", count, "runs", flush=True)
