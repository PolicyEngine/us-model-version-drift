"""pa_calc.py <core folder> <tree> <out.json> <plain|pairs|settled|defaults|single> <here>: the model's answers for the made-up homes.

plain: homes with the same kinds of entries share a run. pairs: the same with another household before each home. settled: the random couples with everything that is true entered
(the month before the move, and each spouse's deductible costs). defaults: everybody has the defaults of the plain inputs entered, as on the website. single: a part of the homes, each alone in a run.
Homes that enter different calculated variables or different single months never share a run, because one entry of a calculated variable empties it for every other home.
"""

import collections
import json
import sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import pa_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
FILL = {K.PENSION: 0, K.SAVE: 0, K.COST: 0, "is_blind": False, "ssi_receives_outside_shelter_support": False, "ssi_shelter_support_value": 0, "ssi_receives_food_from_others": False,
        "ssi_receives_shelter_from_others_in_household": False, "ssi_lives_in_medical_treatment_facility": False, "ssi_medicaid_pays_majority_of_care": False, "is_disabled": False, "is_pregnant": False,
        "takes_up_ssi_if_eligible": True, "takes_up_medicaid_if_eligible": True, K.CARE: "UNKNOWN"}
READ = ["medicaid", "is_medicaid_eligible", "medicaid_category", "msp_cost", "part_d_lis"]


def calculated(name):
    v = SYSTEM.variables[name]
    return bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))


def key(h):
    names, months = set(), set()
    for p in h["people"].values():
        names |= {n for n in p if calculated(n)}
        for value in p.values():
            if isinstance(value, dict):
                months |= {m for m in value if len(m) > 4}
    return (h["year"], tuple(sorted(names)), tuple(sorted(months)))


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        year, tag = str(h["year"]), f"h{n}_"
        for name, p in h["people"].items():
            values = {var: value if isinstance(value, dict) else {year: value} for var, value in p.items()}
            if mode == "defaults":
                for var, value in FILL.items():
                    if var in SYSTEM.variables and not calculated(var):
                        values.setdefault(var, {year: value})
            s["people"][tag + name] = values
        everyone = [tag + p for p in h["people"]]
        for group in ("families", "tax_units", "spm_units"):
            s[group][tag] = {"members": everyone}
        s["households"][tag] = {"members": everyone, "state_code": {year: h["state"]}}
        adults = h.get("adults", 2 if h["couple"] else 1)
        for i, members in enumerate([everyone[:adults], *[[p] for p in everyone[adults:]]]):
            s["marital_units"][f"{tag}m{i}"] = {"members": members}
    return s


def run(homes, take):
    try:
        year = homes[0]["year"]
        sim = Simulation(situation=situation(homes))
        sizes = [len(h["people"]) for h in homes]
        starts = np.cumsum([0, *sizes])
        columns = {}
        for name in READ:
            v = sim.calculate(name, year)
            columns[name] = [str(x) for x in (v.decode_to_str() if hasattr(v, "decode_to_str") else v)] if name == "medicaid_category" else [round(float(x), 2) for x in np.asarray(v)]
        for name in ("ssi", "pa_ssp"):
            columns[name] = [round(float(x), 2) for x in sum(np.round(np.asarray(sim.calculate(name, f"{year}-{m:02d}")).astype(float), 2) for m in range(1, 13))]
        credit = np.asarray(sim.calculate("aca_ptc", year))
        assert len(credit) == len(homes) and len(columns["ssi"]) == starts[-1]
        return [{**{n: c[starts[i] : starts[i + 1]] for n, c in columns.items()}, "aca_ptc": round(float(credit[i]), 2)} for i in take]
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:200]}"] * len(take)


homes = K.all_homes()
if mode == "settled":
    homes = [{**h, "people": h["true"]} for h in homes if h["kind"] == "couple"]
found, count = {}, 0
if mode == "single":
    homes = [h for h in homes if h["kind"] == "named"] + [h for h in homes if h["kind"] == "couple"][::20]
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
            batch = [x for i, h in enumerate(groups[k]) for x in (K.neighbours(h["year"])[i % 4], h)]
            take = range(1, len(batch), 2)
        for h, value in zip(groups[k], run(batch, take), strict=True):
            found[h["id"]] = value
        count += 1
json.dump(found, open(out, "w"))
print(mode, len(homes), "homes in", count, "runs", flush=True)
