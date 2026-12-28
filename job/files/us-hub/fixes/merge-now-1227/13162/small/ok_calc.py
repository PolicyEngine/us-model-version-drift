"""ok_calc.py <core folder> <tree> <out.json> <plain|pairs|defaults|single> <here>: the model's yearly SSI and Oklahoma supplement for the made-up homes.

plain: homes that enter the same calculated variables (and the same months) share a run; others never do, because one entry of a calculated variable empties it for every other home in the run.
pairs: the same with another household before each home. defaults: plain, with the website's default entries filled in. single: some homes alone in a run."""
import collections
import json
import sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import ok_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
FILL = {"ssi_receives_public_income_maintenance": False, "pre_tax_health_insurance_premiums": 0, "child_support_expense": 0, "self_employment_income_before_lsr": 0, "employment_income_before_lsr": 0, "social_security_survivors": 0,
        "unemployment_compensation": 0, "veterans_benefits": 0, "workers_compensation": 0, "alimony_income": 0, "taxable_interest_income": 0, "is_blind": False, "parent_1_id": 0, "parent_2_id": 0}
IDS = ("person_id", "parent_1_id", "parent_2_id")


def calculated(name):
    v = SYSTEM.variables[name]
    return bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))


def key(h):
    names = set()
    for p in [*h["people"].values(), {"ok_tanf": h["tanf"]} if h["tanf"] is not None else {}]:
        for name, value in p.items():
            if calculated(name) or isinstance(value, dict):
                names.add(name + (" " + "/".join(k[5:] or "year" for k in sorted(value)) if isinstance(value, dict) else ""))
    return (h["year"], tuple(sorted(names)))


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        year, tag = str(h["year"]), f"h{n}_"
        spread = lambda p: {var: value if isinstance(value, dict) else {year: value} for var, value in p.items()}  # noqa: B023, E731
        for name, p in h["people"].items():
            values = spread({var: 100 * (n + 1) + v if var in IDS else v for var, v in p.items()})
            if mode == "defaults":
                for var, value in FILL.items():
                    if not calculated(var):
                        values.setdefault(var, {year: value})
            s["people"][tag + name] = values
        everyone = [tag + p for p in h["people"]]
        s["families"][tag] = {"members": everyone}
        s["households"][tag] = {"members": everyone, "state_code": {year: h.get("state", "OK")}}
        s["tax_units"][tag] = {"members": [p for p in everyone if not p.endswith("granny")]}
        if tag + "granny" in everyone:
            s["tax_units"][tag + "granny"] = {"members": [tag + "granny"]}
        apart = [tag + p for p in h["alone"]]
        s["spm_units"][tag] = {"members": [p for p in everyone if p not in apart]}
        for p in apart:
            s["spm_units"][p] = {"members": [p], **(spread({"ok_tanf": h["tanf"]}) if h["tanf"] is not None else {})}
        pair = [tag + p for p in h["people"] if h["couple"] and p in ("parent", "parent2")]
        if pair:
            s["marital_units"][tag] = {"members": pair}
        for p in everyone:
            if p not in pair:
                s["marital_units"][p] = {"members": [p]}
    return s


def run(homes, take):
    """[SSI, supplement] a year of each home in `take` (positions), or the error that stopped the run."""
    try:
        sim = Simulation(situation=situation(homes))
        sides = [np.asarray(sim.calculate(name, homes[0]["year"]), dtype=float) for name in ("ssi", "ok_ssp")]
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:160]}"] * len(take)
    ends = np.cumsum([len(h["people"]) for h in homes])
    assert all(len(x) == ends[-1] for x in sides)
    return [[round(float(x[ends[i] - len(homes[i]["people"]) : ends[i]].sum()), 2) for x in sides] for i in take]


for name in {v for h in K.all_homes() for p in h["people"].values() for v in p} | {"ok_tanf"}:
    assert name in SYSTEM.variables, name
homes = K.all_homes()
found, count = {}, 0
if mode == "single":
    homes = [h for h in homes if h["kind"] != "random"][::4] + [h for h in homes if h["kind"] == "random"][::25]
    for h in homes:
        found[h["id"]] = run([h], [0])[0]
        count += 1
else:
    groups = collections.defaultdict(list)
    for h in homes:
        groups[key(h)].append(h)
    for k in sorted(groups):
        batch, take = groups[k], range(len(groups[k]))
        if mode == "pairs":
            batch = [x for i, h in enumerate(groups[k]) for x in (K.neighbours(h["year"])[i % 2], h)]
            take = range(1, len(batch), 2)
        for h, value in zip(groups[k], run(batch, take), strict=True):
            found[h["id"]] = value
        count += 1
        if mode == "plain" and len(groups[k]) > 5:
            print(len(groups[k]), k, flush=True)
json.dump(found, open(out, "w"))
print(mode, len(homes), "homes in", count, "runs", flush=True)
