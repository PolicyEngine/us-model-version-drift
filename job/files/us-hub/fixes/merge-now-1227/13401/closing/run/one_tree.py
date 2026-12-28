"""one_tree.py <tree> <core> <out>: the POWER grants of the made-up homes with this tree's rules."""
import json, os, pathlib, sys

tree, core, out = sys.argv[1:4]
sys.path[:0] = [core, tree, str(pathlib.Path(__file__).resolve().parent)]
os.chdir(tree)
import policyengine_us  # noqa: E402
from policyengine_us import Simulation  # noqa: E402
import homes as H  # noqa: E402

assert policyengine_us.__file__.startswith(tree), policyengine_us.__file__
r = {}
for year in (2015, 2016, 2026):
    for name, hs in (("homes", H.homes()), ("examples", list(H.EXAMPLES.values()))):
        s = Simulation(situation=H.situation(hs, year))
        r[f"{name} {year}"] = [[round(float(v), 4) for v in s.calculate("wy_power", f"{year}-{m:02}")] for m in range(1, 13)]
        for v in ("tanf", "snap", "household_net_income"):
            r[f"{name} {year} {v}"] = [round(float(x), 2) for x in s.calculate(v, year)]
json.dump(r, open(out, "w"))
