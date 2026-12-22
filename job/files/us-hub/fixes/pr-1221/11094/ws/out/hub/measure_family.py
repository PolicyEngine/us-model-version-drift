"""Runs in one checkout. Writes every number to a JSON file so that two checkouts can be compared."""
import json
import sys

import numpy as np

import policyengine_us
from policyengine_core.enums import EnumArray
from policyengine_us import CountryTaxBenefitSystem, Simulation

ROOT, OUT = sys.argv[1], sys.argv[2]
assert policyengine_us.__file__.startswith(ROOT), policyengine_us.__file__
SYSTEM = CountryTaxBenefitSystem()
result = {}

# 3. Whole households: every variable in the model.
Y = 2026
M = f"{Y}-01"


def build(cases):
    s = {k: {} for k in ("people", "tax_units", "families", "spm_units", "marital_units", "households")}
    for name, case in cases.items():
        people = {f"{name}_{p}": v for p, v in case["people"].items()}
        for p, v in people.items():
            s["people"][p] = {k: {Y: x} for k, x in v.items()}
        members = list(people)
        for j, unit in enumerate(case.get("tax_units", [list(case["people"])])):
            s["tax_units"][f"{name}_t{j}"] = {"members": [f"{name}_{p}" for p in unit]}
        s["families"][name] = {"members": members}
        s["spm_units"][name] = {"members": members, "broadband_cost": {Y: 900}, "phone_cost": {Y: 600}}
        couple = [f"{name}_{p}" for p in case.get("couple", [])]
        if couple:
            s["marital_units"][f"{name}_m"] = {"members": couple}
        for p in members:
            if p not in couple:
                s["marital_units"][f"{name}_{p}_m"] = {"members": [p]}
        s["households"][name] = {"members": members, "state_code": {Y: case.get("state", "OH")}}
    return Simulation(tax_benefit_system=SYSTEM, situation=s)


ESI, MKT = "has_esi", "has_marketplace_health_coverage_at_interview"
DIRECT = "has_non_marketplace_direct_purchase_health_coverage_at_interview"
TRI = "has_tricare_health_coverage_at_interview"


def family(wages, *kids, couple=True, state="OH", mother=None, separate=False):
    people = {"a": {"age": 35, "employment_income": wages}}
    if couple:
        people["b"] = {"age": 33, **(mother or {})}
    for i, (age, *source) in enumerate(kids):
        people[f"k{i}"] = {"age": age, **{x: True for x in source}}
    case = {"people": people, "state": state, "couple": ["a", "b"] if couple else []}
    if separate:
        case["tax_units"] = [["a"] + [p for p in people if p.startswith("k")], ["b"]]
    return case


CASES = {
    "esi10": family(49_176, (10, ESI)),
    "esi3": family(54_640, (3, ESI)),
    "infantmother": family(66_000, (0, ESI), (3,), mother={"is_breastfeeding": True, "is_female": True, "is_mother": True}),
}
WORDS = ("medicaid", "chip", "wic", "lifeline", "aca_", "premium_tax", "snap", "tanf", "school_meal", "head_start", "liheap", "ccdf",
         "broadband", "categorical", "household_net_income", "household_benefits", "household_health", "spm_unit_net_income",
         "spm_unit_benefits", "csfp", "tefap", "summer", "commodity")
STATE = tuple(f"{x.name.lower()}_" for x in SYSTEM.variables["state_code"].possible_values if x.name not in ("OH", "IN", "OR", "ME", "OK", "HI"))


def wanted(name):
    return any(w in name for w in WORDS) and not name.startswith(STATE)


dump, order = {}, {}
errors = {}
for name, case in CASES.items():
    sim = build({name: case})
    order[name] = list(case["people"])
    dump[name] = {}
    print(name, flush=True)
    for v in [x for x in SYSTEM.variables.values() if wanted(x.name)]:
        when = {"year": Y, "month": M, "eternity": Y}.get(str(v.definition_period), Y)
        try:
            x = sim.calculate(v.name, when)
            if isinstance(x, EnumArray):
                x = x.decode_to_str()
            x = np.asarray(x)
            dump[name][v.name] = [round(float(i), 2) if x.dtype.kind in "fiub" else str(i) for i in x]
        except Exception as error:
            errors[v.name] = repr(error)[:120]
result["households"], result["order"], result["errors"] = dump, order, errors
json.dump(result, open(OUT, "w"))
print("wrote", OUT, "variables", {k: len(v) for k, v in dump.items()}, "errors", errors)
