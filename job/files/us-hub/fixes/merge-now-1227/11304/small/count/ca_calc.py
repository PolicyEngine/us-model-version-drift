"""ca_calc.py <core> <tree> <out.json> <mode> <here>: the model's amounts.

plain: homes with the same set of calculated entries share a run. pairs: a second household before each home, in another state, with other wages, which doesn't buy at full price.
national-YEAR: homes of all states in one run. california-YEAR: the California homes of that run alone.
"""
import collections, json, sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import ca_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

VARS = set(CountryTaxBenefitSystem().variables)
COLS = ["aca_ptc", "assigned_aca_ptc", "used_aca_ptc", "marketplace_net_premium", "effective_takes_up_aca", "ca_premium_subsidy", "assigned_ca_premium_subsidy"]


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        y, tag = str(h["year"]), f"h{n}_"
        names = [f"{tag}p{i}" for i in range(len(h["people"]))]
        for name, (age, wage, role) in zip(names, h["people"]):
            s["people"][name] = {"age": {y: age}, "employment_income": {y: wage}, "is_tax_unit_head": {y: role == "head"}, "is_tax_unit_spouse": {y: role == "spouse"}, "is_tax_unit_dependent": {y: role in ("child", "elder")}}
            if role == "claimed":  # a spouse whom somebody else can claim: a policy for two families
                s["people"][name] |= {"is_tax_unit_spouse": {y: True}, "claimable_as_dependent_on_another_return": {y: True}}
            if h["medicaid"] and role == "head" and "medicaid_transitional_coverage_months" in VARS:  # aba8f7cd36 doesn't have it
                s["people"][name]["medicaid_transitional_coverage_months"] = {y: h["medicaid"]}
        unit = {k: {y + m: x for m, x in v.items()} if isinstance(v, dict) else {y: v} for k, v in h["unit"].items() if k in VARS}
        s["tax_units"][tag] = {"members": names, **unit}
        s["families"][tag] = {"members": names}
        s["spm_units"][tag] = {"members": names}
        s["households"][tag] = {"members": names, "state_code": {y: h["state"]}}
        pair = [x for x, p in zip(names, h["people"]) if p[2] in ("head", "spouse", "claimed")]
        s["marital_units"][tag] = {"members": pair}
        for x in names:
            if x not in pair:
                s["marital_units"][x] = {"members": [x]}
    return s


def run(homes, take, more=()):
    try:
        sim, year = Simulation(situation=situation(homes)), homes[0]["year"]
        got = {c: np.asarray(sim.calculate(c, year), dtype=float) for c in COLS}
        for c in more:
            got[c] = np.asarray(sim.calculate(c, year, map_to="tax_unit"), dtype=float)
        assert all(len(v) == len(homes) for v in got.values())
        return [{c: round(float(v[i]), 3) for c, v in got.items()} for i in take]
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:160]}"] * len(take)


found = {}
if mode.startswith(("national", "california")):
    homes = K.national(int(mode.split("-")[1]))
    if mode.startswith("california"):
        homes = [h for h in homes if h["state"] == "CA"]
    for h, v in zip(homes, run(homes, range(len(homes)), ("income_tax", "household_net_income", "healthcare_benefit_value"))):
        found[h["id"]] = v
else:
    groups = collections.defaultdict(list)
    for h in K.HOMES:
        groups[h["year"], tuple(h["calc"])].append(h)
    for k in sorted(groups):
        batch, take = groups[k], range(len(groups[k]))
        if mode == "pairs":
            batch = [x for h in batch for x in ({**h, "state": "TX" if h["state"] == "CA" else "CA", "people": [(a, round(w * 1.3), r) for a, w, r in h["people"]], "unit": {**h["unit"], "takes_up_unsubsidized_aca_marketplace": False}}, h)]
            take = range(1, len(batch), 2)
        for h, v in zip(groups[k], run(batch, take), strict=True):
            found[h["id"]] = v
json.dump(found, open(out, "w"))
print(mode, len(found), "homes, stops", sum(isinstance(v, str) for v in found.values()), next((v for v in found.values() if isinstance(v, str)), ""), flush=True)
