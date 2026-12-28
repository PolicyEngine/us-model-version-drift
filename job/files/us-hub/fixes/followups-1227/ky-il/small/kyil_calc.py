"""kyil_calc.py <core folder> <tree> <out.json> <plain|defaults|alone>: the model's amounts for the made-up homes.

Homes that enter different calculated variables never share a run, because one entry of a calculated variable empties it for every other home.
"""

import collections
import json
import sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import kyil_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
READ = {
    "KY child care": ("ky_ccap",),
    "IL child care": ("il_ccap_copay", "il_ccap"),
    "IL family planning": ("il_fpp_income_level", "il_fpp_income_eligible"),
}
FILL = {
    "is_incapable_of_self_care": False,
    "ky_ccap_child_can_care_for_self": False,
    "il_ccap_works_in_child_care": False,
    "is_disabled": False,
    "has_developmental_delay": False,
    "is_under_court_supervision": False,
    "qualified_medicaid_waiver_payments": 0,
    "tax_exempt_interest_income": 0,
}


def known(name):
    return name in SYSTEM.variables


def calculated(name):
    v = SYSTEM.variables[name]
    return bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))


def entries(h):
    names = {name for p in h["people"].values() for name in p if known(name)}
    return tuple(sorted(name for name in names if calculated(name)))


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for h in homes:
        year, tag = str(h["year"]), f"h{h['id']}_"
        for name, p in h["people"].items():
            values = {}
            for var, value in p.items():
                if known(var):
                    values[var] = value if isinstance(value, dict) else {year: value}
            if mode == "defaults":
                for var, value in FILL.items():
                    if known(var):
                        values.setdefault(var, {year: value})
            s["people"][tag + name] = values
        everyone = [tag + p for p in h["people"]]
        s["families"][tag] = {"members": everyone}
        s["households"][tag] = {"members": everyone, "state_code": {year: h["state"]}, "county_str": {year: h["county"]}}
        s["spm_units"][tag] = {"members": everyone}
        if h["bill"] is not None:
            s["spm_units"][tag]["spm_unit_pre_subsidy_childcare_expenses"] = {year: h["bill"]}
        for key, plural in (("tax", "tax_units"), ("marital", "marital_units")):
            for n, unit in enumerate(h[key]):
                s[plural][f"{tag}{n}"] = {"members": [tag + p for p in unit]}
    return s


def run(homes, found):
    year = homes[0]["year"]
    sim = Simulation(situation=situation(homes))
    for var in READ[homes[0]["program"]]:
        values = np.asarray(sim.calculate(var, year))
        at = 0
        for h in homes:
            n = len(h["people"]) if SYSTEM.variables[var].entity.key == "person" else 1
            got = [float(v) for v in values[at : at + n]]
            found[h["id"]][var] = got if SYSTEM.variables[var].entity.key == "person" else got[0]
            at += n
        assert at == len(values), (var, at, len(values))


homes = K.all_homes()
if mode == "alone":
    named = [h for h in homes if h["kind"] != "random"]
    homes = named + [h for h in homes if h["kind"] == "random"][::40]
groups = collections.defaultdict(list)
for h in homes:
    groups[(h["program"], h["year"], entries(h), h["id"] if mode == "alone" else 0)].append(h)
found = {h["id"]: {} for h in homes}
for key in sorted(groups):
    run(groups[key], found)
shown = collections.Counter({(k[0], k[1], k[2]): len(v) for k, v in groups.items()}) if mode != "alone" else {}
json.dump({"found": found, "groups": [[list(map(str, k)), n] for k, n in shown.items()]}, open(out, "w"))
print(mode, len(homes), "homes in", len(groups), "runs", flush=True)
