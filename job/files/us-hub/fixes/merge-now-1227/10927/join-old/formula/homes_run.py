"""homes_run.py <tree> <core> <out>: made-up West Virginia homeowners in 2026 with ordinary entries only; no calculated variable is entered."""
import itertools, json, os, pathlib, sys

tree, core, out = sys.argv[1:4]
sys.path[:0] = [core, tree]
os.chdir(tree)
import policyengine_us  # noqa: E402
from policyengine_us import Simulation  # noqa: E402

assert policyengine_us.__file__.startswith(tree), policyengine_us.__file__
Y = 2026
homes = []
incomes = [0, 6_000, 12_000, 18_000, 24_000, 30_000, 36_000, 48_000, 60_000, 72_000, 90_000]
taxes = [0, 200, 485, 725, 1_000, 1_800, 3_000]
# kind, age, married, dependent children, adult relative on a return of their own, covered tax entered
kinds = {
    "younger single": (45, False, 0, False, 0), "younger couple, two children": (40, True, 2, False, 0),
    "senior single, no covered tax": (70, False, 0, False, 0), "senior couple, no covered tax": (70, True, 0, False, 0),
    "senior single, covered tax 200": (70, False, 0, False, 200), "senior with adult child, covered tax 200": (70, False, 0, True, 200),
    "younger single with adult relative": (45, False, 0, True, 0),
}
for kind, (age, married, kids, relative, covered) in kinds.items():
    for y, t in itertools.product(incomes, taxes):
        if covered and t < covered:
            continue
        homes.append([kind, age, married, kids, relative, covered, y, t])
s = {k: {} for k in ("people", "tax_units", "families", "spm_units", "marital_units", "households")}
owner = []
for i, (kind, age, married, kids, relative, covered, y, t) in enumerate(homes):
    p = [f"o{i}"]
    s["people"][p[0]] = {"age": {Y: age}, ("taxable_private_pension_income" if age >= 65 else "employment_income"): {Y: y}, "real_estate_taxes": {Y: t}, "assessed_property_value": {Y: 90_000}}
    if married:
        s["people"][f"s{i}"] = {"age": {Y: age}}; p.append(f"s{i}")
    couple = list(p)
    for k in range(kids):
        s["people"][f"k{i}_{k}"] = {"age": {Y: 8}}; p.append(f"k{i}_{k}")
        s["marital_units"][f"mk{i}_{k}"] = {"members": [f"k{i}_{k}"]}
    s["marital_units"][f"m{i}"] = {"members": couple}
    unit = {"members": list(p)}
    if covered:
        unit["wv_sctc_property_tax_paid_on_covered_value"] = {Y: covered}
    owner.append(len(s["tax_units"])); s["tax_units"][f"t{i}"] = unit
    everybody = list(p)
    if relative:
        s["people"][f"r{i}"] = {"age": {Y: 35}, "employment_income": {Y: 20_000}}
        s["tax_units"][f"tr{i}"] = {"members": [f"r{i}"]}; s["marital_units"][f"mr{i}"] = {"members": [f"r{i}"]}; everybody.append(f"r{i}")
    for g in ("families", "spm_units"):
        s[g][f"{g[0]}{i}"] = {"members": list(everybody)}
    s["households"][f"h{i}"] = {"members": list(everybody), "state_code": {Y: "WV"}}
sim = Simulation(situation=s)
r = {"homes": homes}
for name, v in (("wv_income_tax", "wv_income_tax"), ("wv_sctc", "wv_sctc"), ("heptc", "wv_homestead_excess_property_tax_credit")):
    x = sim.calculate(v, Y)
    r[name] = [float(x[j]) for j in owner]
json.dump(r, open(out, "w"))
