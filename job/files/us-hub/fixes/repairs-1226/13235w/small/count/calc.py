"""One calculation: calc.py <tree> <core> <main|now> <year> <file>. Writes the amounts for the made-up homes."""
import json, os, sys

tree, core, which, year, path = sys.argv[1:]
sys.path[:0] = [core, tree, os.path.dirname(os.path.abspath(__file__))]
os.chdir(tree)
import draw
from policyengine_us import Simulation

year, new, out = int(year), which == "now", {}


def run(name, homes, settled, variables):
    s = Simulation(situation=draw.situation(homes, year, settled, new))
    for v in variables:
        out[f"{name} {v}"] = [round(float(x), 4) for x in s.calculate(v, year)]
    print(which, year, name, len(homes), flush=True)


homes = draw.homes(year, 800)
run("open", homes, False, ["tip_income_deduction", "income_tax"])
if new:
    run("settled", homes, True, ["tip_income_deduction"])
run("sweep", draw.sweep(year), False, ["tip_income_deduction", "income_tax"])
json.dump(out, open(path, "w"))
