"""mt_calc.py <core folder> <tree> <out.json> <plain|pairs|defaults|single|duo> <here>: the model's yearly Maine cash aid for the made-up homes.

plain: homes with the same kinds of entries share a run. pairs: the same with another household before each home. single: each home alone in a run. duo: one other household before it, each of seven kinds.
Homes that enter different calculated variables never share a run in plain, because one entry of a calculated variable empties it for every other home.
"""

import collections
import json
import sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import mt_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
FILL = {"is_in_secondary_school": False, "is_pregnant": False, "current_pregnancy_month": 0, "bank_account_assets": 0, "employment_income": 0}
FILL_SPM = {"me_tanf_countable_real_estate_equity": -1}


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
                names.add(name + (" " + "/".join(sorted({"year" if len(k) == 4 else k[5:] if len(value) < 12 else "month" for k in value})) if isinstance(value, dict) else ""))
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
        if h["groups"]:
            s["tax_units"].update({f"{tag}return{i}": {"members": [tag + p for p in group]} for i, group in enumerate(h["groups"])})
        elif h["returns"] == 1:
            s["tax_units"][tag] = {"members": everyone}
        else:
            s["tax_units"].update({f"{p}_return": {"members": [p]} for p in everyone})
        s["households"][tag] = {"members": everyone, "state_code": {year: "ME"}}
        if h["equity"] or mode == "defaults":
            s["households"][tag]["household_other_real_estate_equity"] = {year: h["equity"]}
        s["spm_units"][tag] = {"members": everyone, **spread(h["spm"])}
        if mode == "defaults":
            for var, value in FILL_SPM.items():
                if known(var):
                    s["spm_units"][tag].setdefault(var, {year: value})
        adults = [tag + p for p in h["people"] if p.startswith("adult")][: 1 if h["single"] else None]
        s["marital_units"][tag] = {"members": adults}
        for p in everyone:
            if p not in adults:
                s["marital_units"][p] = {"members": [p]}
    return s


def run(homes, take):
    """The yearly amount of each home in `take` (positions), or the error that stopped the run."""
    try:
        values = np.asarray(Simulation(situation=situation(homes)).calculate("me_tanf", homes[0]["year"]))
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:160]}"] * len(take)
    assert len(values) == len(homes)
    return [round(float(values[i]), 2) for i in take]


homes = K.all_homes()
found, count = {}, 0
if mode in ("single", "duo"):
    some = [h for h in homes if h["kind"] == "random"]
    homes = [h for h in homes if h["kind"] != "random"] + some[::25] + [h for h in some if "enters: january" in h["note"] and h["id"] % 25][:20] + [h for h in some if "enters: one month" in h["note"] and h["id"] % 25][:20] + [h for h in some if "pregnant pupil" in h["note"] and h["id"] % 25][:10]
    for h in homes:
        if mode == "single":
            found[h["id"]] = run([h], [0])[0]
        else:
            others = K.neighbours(h["year"])
            enters = any(isinstance(v, dict) for p in h["people"].values() for v in p.values())
            use = others if enters else [others[h["id"] % 7]]
            found[h["id"]] = {o["kind"]: run([o, h], [1])[0] for o in use}
        count += 1
else:
    groups = collections.defaultdict(list)
    for h in homes:
        groups[key(h)].append(h)
    for k in sorted(groups):
        batch, take = groups[k], range(len(groups[k]))
        if mode == "pairs":
            batch = [x for i, h in enumerate(groups[k]) for x in (K.neighbours(h["year"])[i % 7], h)]
            take = range(1, len(batch), 2)
        for h, value in zip(groups[k], run(batch, take), strict=True):
            found[h["id"]] = value
        count += 1
        if mode == "plain":
            print(len(groups[k]), k, flush=True)
json.dump(found, open(out, "w"))
print(mode, len(homes), "homes in", count, "runs", flush=True)
