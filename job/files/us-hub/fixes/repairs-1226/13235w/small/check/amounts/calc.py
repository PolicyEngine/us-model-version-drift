"""One calculation: calc.py <tree> <core> <main|now> <year> <file>. Writes the amounts for the reader's made-up homes."""
import json, os, sys

tree, core, which, year, path = sys.argv[1:]
sys.path[:0] = [core, tree, os.path.dirname(os.path.abspath(__file__))]
os.chdir(tree)
import draw
from policyengine_us import Simulation

year, new, out = int(year), which == "now", {}
homes = draw.homes(year, 800)
for name, settled in (("open", False), ("settled", True)):
    if settled and not new:
        continue
    s = Simulation(situation=draw.situation(homes, year, settled, new))
    for v in ("tip_income_deduction", "income_tax"):
        out[f"{name} {v}"] = [float(x) for x in s.calculate(v, year)]
    print(which, year, name, len(homes), flush=True)
json.dump(out, open(path, "w"))
