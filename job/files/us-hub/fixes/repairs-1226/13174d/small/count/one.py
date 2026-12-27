"""One model on the made-up households: one.py <tree> <core> <out.json>"""
import json, sys

tree, core, out = sys.argv[1:4]
sys.path[:0] = [core, tree, "/w/us-hub-count"]
import homes
import numpy as np
import policyengine_us
from policyengine_us import Simulation

assert policyengine_us.__file__.startswith(tree), policyengine_us.__file__
R = {}


def get(sim, name, year, to=None):
    v = sim.calculate(name, year, map_to=to) if to else sim.calculate(name, year)
    return [float(x).hex() for x in np.asarray(v, dtype=float)]


def broadband(tag, sit, years=(2024,)):
    sim = Simulation(situation=sit)
    R[tag] = {f"{n}|{y}": get(sim, n, y) for y in years for n in ("acp", "is_acp_eligible", "broadband_cost_after_lifeline")}
    R[tag]["net"] = get(sim, "household_net_income", 2024)
    R[tag]["pell"] = get(sim, "pell_grant", 2024, "spm_unit")
    print(tag, "done", flush=True)


for tag, grant in (("parents, zero", 0), ("parents, grant", 1000), ("parents, nothing", None)):
    broadband(tag, homes.parents(grant)[0])
for tag, earlier in (("families, earlier year", True), ("families, no earlier year", False)):
    sit = homes.families(1200, earlier)[0]
    broadband(tag, sit, (2022, 2023, 2024))
    if "now-tree" in tree:
        # The other routes to the benefit: every Pell Grant at zero.
        for p in sit["people"].values():
            p["pell_grant"] = {y: 0 for y in (2022, 2023, 2024)}
        broadband(tag + ", other routes", sit)
for y, n, m in ((2024, 134, 100), (2025, 133, 100), (2026, 133, 100)):
    for kind, count in (("single", n), ("parent", m)):
        sim = Simulation(situation=homes.minimum(y, count, kind, 500 if kind == "single" else 900)[0])
        R[f"minimum {kind} {y}"] = dict(
            pell=get(sim, "pell_grant", y, "tax_unit"),
            tax=get(sim, "pell_grant_head_income_tax_paid", y),
            amt=get(sim, "alternative_minimum_tax", y - 2),
        )
        print("minimum", kind, y, "done", flush=True)
for y in (2022, 2024, 2026):
    sim = Simulation(situation=homes.filers(y, 800)[0])
    R[f"filers {y}"] = dict(amt=get(sim, "alternative_minimum_tax", y), tax=get(sim, "income_tax", y))
    print("filers", y, "done", flush=True)
for y in (2021, 2022):
    sit = homes.new()
    for k, tribal in enumerate((False, True)):
        homes.add(
            sit,
            f"f{k}x",
            [{"age": {y: 35}, "employment_income": {y: 0}}],
            None,
            {"broadband_cost_after_lifeline": {y: 1200}, "enrolled_in_ebb": {y: True}},
            {"state_code": {y: "TX"}, "is_on_tribal_land": {y: tribal}},
        )
    sim = Simulation(situation=sit)
    print("enrolled in the Emergency Broadband Benefit,", y, "ebb", sim.calculate("ebb", y).tolist(), "acp", sim.calculate("acp", y).tolist(), flush=True)
json.dump(R, open(out, "w"))
