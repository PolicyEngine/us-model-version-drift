"""Years before 2013: what main answers must still come. early.py <core> <tree> <out.json>"""
import json, sys
core, tree, out = sys.argv[1:4]
sys.path[:0] = [core, tree]
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from policyengine_us import Simulation
from named import P
from sim import situation

VARS = ["ar_tea_immigration_status_eligible", "ar_tea_qualifying_child", "ar_tea_unit_member", "ar_tea_income_and_resources_count", "ar_tea_resources_eligible", "ar_tea_income_eligible", "ar_tea_eligible", "ar_tea_maximum_benefit", "ar_tea", "is_snap_resource_excluded_person", "snap_countable_resources", "meets_snap_asset_test", "meets_snap_categorical_eligibility", "snap_unearned_income", "is_snap_eligible", "snap"]
one = lambda n: [[i] for i in range(n)]
SETS = {
    "parent and child": dict(people=[P(36, own=1), P(8)], taxes=[[0, 1]]),
    "parent on SSI, support, child, child on SSI, second parent": dict(people=[P(39, own=2, ssi=True, support=9600), P(3, (1, 0)), P(8, (1, 4), ssi=True), P(37, own=2)], taxes=[[0, 1, 2], [3]]),
    "sibling of 23 with 9,000, TANF entered": dict(people=[P(45, own=2), P(6, (1, 0)), P(23, (1, 0), assets=9000)], taxes=[[0, 1], [2]], unit={"tanf": 1200}),
    "man who may be the father with 2,900, TANF entered": dict(people=[P(36, own=1), P(7, (1, 0)), P(40, assets=2900)], taxes=[[0, 1], [2]], unit={"tanf": 1200}),
    "man who may be the father with 2,900": dict(people=[P(36, own=1), P(7, (1, 0)), P(40, assets=2900)], taxes=[[0, 1], [2]]),
    "boy of 17 files alone with 2,900, TANF entered": dict(people=[P(40), P(8, (1, 0)), P(17, assets=2900)], taxes=[[0, 1], [2]], unit={"tanf": 1200}),
    "boy of 17 files alone with 2,900": dict(people=[P(40), P(8, (1, 0)), P(17, assets=2900)], taxes=[[0, 1], [2]]),
    "two grandparents, 2,900, TANF entered": dict(people=[P(52), P(50, assets=2900), P(6, (91, 92))], taxes=[[0, 1, 2]], unit={"tanf": 1200}),
    "two families, TANF entered": dict(people=[P(45, own=2), P(6, (1, 0)), P(23, (1, 0), own=1), P(2, (3, 0))], taxes=[[0, 1], [2, 3]], unit={"tanf": 1200}),
}
got = {}
for name, f in SETS.items():
    f["marital"] = one(len(f["people"]))
    for year in range(1996, 2013):
        sim = None; f["year"] = year
        for var in VARS:
            try:
                if sim is None: sim = Simulation(situation=situation([f], year, False))
                got[f"{name} | {year} | {var}"] = [round(float(x), 2) for x in np.atleast_1d(np.asarray(sim.calculate(var, f"{year}-07")))]
            except Exception as e:
                got[f"{name} | {year} | {var}"] = "ERROR " + " ".join(str(e).split())[:160]; sim = None
json.dump(got, open(out, "w"))
