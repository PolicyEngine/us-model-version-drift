"""ks_calc.py <core folder> <tree> <out.json> <mode> <part> <of> <here>: the model's yearly help for the made-up homes.

plain: homes that enter the same calculated variables share a run. pairs: another home before each home. defaults: everybody has the defaults of the plain inputs entered, as on the website.
single: homes alone, each in a run of its own. Homes that enter different calculated variables never share a run.
"""

import collections
import json
import sys

core, tree, out, mode, part, of, here = sys.argv[1:8]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import ks_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
FILL = {K.PAY: 0, K.HOURS: 0, K.WEEKS: 0, K.BIZ: 0, "sstb_self_employment_income_before_lsr": 0, "farm_operations_income": 0, K.GROSS: -1, K.COST: 0, K.COUNT: 0, "parent_1_id": 0, "parent_2_id": 0, K.DISABLED: False, K.HIGH: False}


def calculated(name):
    v = SYSTEM.variables[name]
    return bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))


def key(h):
    return h["year"], tuple(sorted({n for p in h["people"].values() for n in p if n in SYSTEM.variables and calculated(n)}))


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    first = []
    for n, h in enumerate(homes):
        year, tag = str(h["year"]), f"h{n}_"
        months = [f"{year}-{m:02d}" for m in range(1, 13)]
        names = list(h["people"])
        for name, p in h["people"].items():
            values = {var: {year: value} for var, value in p.items() if var in SYSTEM.variables}
            if mode == "defaults":
                for var, value in FILL.items():
                    if var in SYSTEM.variables and not calculated(var):
                        values.setdefault(var, {year: value})
            if p.get("childcare_hours_per_week"):
                values["ks_ccap_provider_type"] = {m: "CENTER" for m in months}
            s["people"][tag + name] = values
        everyone = [tag + p for p in names]
        s["families"][tag] = {"members": everyone}
        s["households"][tag] = {"members": everyone, "state_code": {year: "KS"}, "county": {year: "FINNEY_COUNTY_KS"}}
        first.append(len(s["spm_units"]))
        for unit in sorted(set(h["units"])):
            s["spm_units"][f"{tag}u{unit}"] = {"members": [tag + p for p, u in zip(names, h["units"]) if u == unit], "spm_unit_pre_subsidy_childcare_expenses": {year: 0 if unit else h["bill"] * 12}, "is_tanf_enrolled": {m: h["tanf"] for m in months}}
        for ret in sorted(set(h["returns"])):
            s["tax_units"][f"{tag}r{ret}"] = {"members": [tag + p for p, r in zip(names, h["returns"]) if r == ret]}
        for i, p in enumerate(names):
            two = h["couple"] and (i == 0 or p in h["couple"])
            s["marital_units"].setdefault(f"{tag}m{'pair' if two else i}", {"members": []})["members"].append(tag + p)
    return s, first


def run(homes, take):
    try:
        year = homes[0]["year"]
        made, first = situation(homes)
        sim = Simulation(situation=made)
        help_ = [np.asarray(sim.calculate("ks_ccap", f"{year}-{m:02d}"), dtype=float) for m in range(1, 13)]
        passes = np.asarray(sim.calculate("ks_ccap_activity_eligible", f"{year}-05"), dtype=bool)
        total = np.sum(help_, 0)
        assert len(total) == len(made["spm_units"])
        return [{"aid": round(float(total[first[i]]), 2), "passes": bool(passes[first[i]])} for i in take]
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:300]}"] * len(take)


homes = K.all_homes()
found, count = {}, 0
if mode == "single":
    some = [h for h in homes if h["ordinary"]][:140] + [h for h in homes if not h["ordinary"]][::6]
    for h in some[int(part) :: int(of)]:
        found[h["id"]] = run([h], [0])[0]
        count += 1
else:
    groups = collections.defaultdict(list)
    for h in homes:
        groups[key(h)].append(h)
    for k in sorted(groups):
        batch, take = groups[k], range(len(groups[k]))
        if mode == "pairs":
            batch = [x for i, h in enumerate(groups[k]) for x in (K.neighbours(h["year"])[i % 3], h)]
            take = range(1, len(batch), 2)
        for h, value in zip(groups[k], run(batch, take), strict=True):
            found[h["id"]] = value
        count += 1
        print(k, len(groups[k]), flush=True)
json.dump(found, open(out, "w"))
print(mode, len(found), "homes in", count, "runs", flush=True)
