"""ct_calc.py <core folder> <tree> <out.json> <plain|pairs|defaults|single> <here>: the model's yearly Care 4 Kids payment for the made-up homes.

plain: homes that enter the same calculated variables share a run, because one entry of a calculated variable empties it for every other home in the run. pairs: the same, with another
household before each home. defaults: plain, with the default of every plain entry stored, as the website does. single: every named home and one drawn home in fifteen, alone."""
import collections, json, sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import ct_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
FILL = {"is_disabled": False, "is_incapable_of_self_care": False, "own_children_in_household": 0, "self_employment_income": 0}


def calculated(name):
    v = SYSTEM.variables[name]
    return bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))


def key(h):
    """Homes with entries by month never stand beside homes with entries of the same variables for the year, except in pairs."""
    entries = [(name, value) for p in [*h["people"].values(), h["spm"]] for name, value in p.items() if name in SYSTEM.variables and calculated(name)]
    return h["year"], tuple(sorted({name + (" by month" if isinstance(value, dict) else "") for name, value in entries}))


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        year, tag = str(h["year"]), f"h{n}_"
        # Main doesn't know the entries about a second parent.
        spread = lambda p: {var: value if isinstance(value, dict) else {year: value} for var, value in p.items() if var in SYSTEM.variables}  # noqa: B023, E731
        for name, p in h["people"].items():
            s["people"][tag + name] = spread({**(FILL if mode == "defaults" else {}), **p})
        everyone = [tag + p for p in h["people"]]
        s["families"][tag] = {"members": everyone}
        s["tax_units"][tag] = {"members": everyone}
        s["households"][tag] = {"members": everyone, "state_code": {year: "CT"}, "county_str": {year: h["county"]}}
        s["spm_units"][tag] = {"members": everyone, **spread({**({K.TOTAL: 0} if mode == "defaults" else {}), **h["spm"]})}
        adults = [tag + p for p in h["people"] if p.startswith("adult")]
        s["marital_units"][tag] = {"members": adults}
        for p in everyone:
            if p not in adults:
                s["marital_units"][p] = {"members": [p]}
    return s


def run(homes, take):
    try:
        sim = Simulation(situation=situation(homes))
        year = homes[0]["year"]
        values = sum(np.asarray(sim.calculate("ct_c4k", f"{year}-{m:02d}"), dtype=np.float64) for m in range(1, 13))
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:160]}"] * len(take)
    assert len(values) == len(homes)
    return [round(float(values[i]), 2) for i in take]


homes, found, count = K.all_homes(), {}, 0
if mode == "single":
    named = [h for h in homes if h["note"] == ""]
    for h in named + [h for h in homes if h["note"]][::15]:
        found[h["id"]] = run([h], [0])[0]
        count += 1
else:
    groups = collections.defaultdict(list)
    for h in homes:
        groups[key(h)].append(h)
    for k in sorted(groups):
        batch, take = groups[k], range(len(groups[k]))
        if mode == "pairs":
            # The neighbours enter charges and hours, so nothing that a home leaves out is calculated for it here: the same as an empty entry.
            batch = [x for i, h in enumerate(groups[k]) for x in (K.neighbours(h["year"])[i % 3], h)]
            take = range(1, len(batch), 2)
        for h, value in zip(groups[k], run(batch, take), strict=True):
            found[h["id"]] = value
        count += 1
        if mode == "plain":
            print(len(groups[k]), k, flush=True)
json.dump(found, open(out, "w"))
print(mode, len(found), "homes in", count, "runs", flush=True)
