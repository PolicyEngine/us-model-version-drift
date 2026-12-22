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

# 1. The highest whole monthly income that qualifies, ages 0, 3 and 10, sizes 1 to 12, 2026.
def children(rows, year):
    people, households = {}, {}
    for i, row in enumerate(rows):
        row = dict(row)
        state = row.pop("state", "OH")
        people[f"p{i}"] = {k: {year: v} for k, v in row.items()}
        households[f"h{i}"] = {"members": [f"p{i}"], "state_code": {year: state}}
    return Simulation(tax_benefit_system=SYSTEM, situation={"people": people, "households": households})


FC = {0: "is_infant_for_medicaid", 3: "is_young_child_for_medicaid", 10: "is_older_child_for_medicaid"}
sheet = {}
for coverage in ("has_esi", None):
    rows, keys = [], []
    for size in range(1, 13):
        fpg = 15_960 + 5_680 * (size - 1)
        for age in FC:
            for ratio, name in ((1.61, "insured"), (2.11, "uninsured")):
                centre = int(fpg * ratio / 12)
                for monthly in range(centre - 3, centre + 5):
                    row = {"age": age, "medicaid_household_size": size, "medicaid_household_income": monthly * 12}
                    if coverage:
                        row[coverage] = True
                    rows.append(row)
                    keys.append((size, age, name, monthly))
    sim = children(rows, 2026)
    got = {age: np.asarray(sim.calculate(v, 2026)) for age, v in FC.items()}
    for i, (size, age, name, monthly) in enumerate(keys):
        if got[age][i]:
            k = f"{coverage}|{name}|{size}|{age}"
            sheet[k] = max(sheet.get(k, 0), monthly)
result["ceilings"] = sheet

# 2. Every state, age, coverage source, income level and year.
import itertools

STATES = [s.name for s in SYSTEM.variables["state_code"].possible_values if len(s.name) == 2]
SOURCES = [None, "has_esi", "has_marketplace_health_coverage_at_interview",
           "has_non_marketplace_direct_purchase_health_coverage_at_interview", "medicare_enrolled",
           "has_tricare_health_coverage_at_interview", "has_champva_health_coverage_at_interview",
           "has_va_health_coverage_at_interview", "has_indian_health_service_coverage_at_interview",
           "has_medicaid_health_coverage_at_interview", "has_other_means_tested_health_coverage_at_interview"]
sweep = {}
for year in (2014, 2015, 2016, 2018, 2026, 2030):
    grid = list(itertools.product(STATES, (0, 1, 5, 6, 18, 19), SOURCES, (1.0, 1.55, 1.62, 1.9, 2.1, 2.2)))
    rows = []
    for state, age, source, level in grid:
        row = {"state": state, "age": age, "medicaid_income_level": level}
        if source:
            row[source] = True
        rows.append(row)
    for name in ("is_medicaid_eligible", "is_chip_eligible", "medicaid_child_has_other_coverage"):
        try:
            sim = children(rows, year)
            values = np.asarray(sim.calculate(name, year)).astype(int)
            sweep[f"{year}|{name}"] = "".join(map(str, values))
        except Exception as error:
            sweep[f"{year}|{name}"] = "ERROR " + repr(error)[:300]
result["sweep"] = sweep
result["grid"] = [list(map(str, g)) for g in grid]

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
    "none10": family(49_176, (10,)),
    "market10": family(49_176, (10, MKT)),
    "direct10": family(49_176, (10, DIRECT)),
    "tricare10": family(49_176, (10, TRI)),
    "esi10low": family(43_000, (10, ESI)),
    "esi10high": family(60_000, (10, ESI)),
    "esi3": family(54_640, (3, ESI)),
    "infantmother": family(66_000, (0, ESI), (3,), mother={"is_breastfeeding": True, "is_female": True, "is_mother": True}),
    "single": family(38_952, (10, ESI), couple=False),
    "separate": family(38_952, (10, ESI), separate=True),
    "esi18": family(49_176, (18, ESI)),
    "ky": family(49_176, (10, ESI), state="KY"),
    "sc": family(49_176, (10, ESI), state="SC"),
    "pregnant17": {"people": {"a": {"age": 40, "employment_income": 49_176}, "b": {"age": 40},
                               "k0": {"age": 17, "has_esi": True, "is_pregnant": True, "is_female": True}}, "couple": ["a", "b"]},
}
dump, order = {}, {}
errors = {}
for name, case in CASES.items():
    sim = build({name: case})
    order[name] = list(case["people"])
    dump[name] = {}
    for v in SYSTEM.variables.values():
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
print("wrote", OUT, "variables", len(SYSTEM.variables), "errors", len(errors))
