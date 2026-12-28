"""one_tree.py <tree> <core> <out>: New Mexico tax of the made-up homes with this tree's rules."""
import json, os, pathlib, sys

tree, core, out = sys.argv[1:4]
sys.path[:0] = [core, tree, str(pathlib.Path(__file__).resolve().parent)]
os.chdir(tree)
import policyengine_us  # noqa: E402
from policyengine_us import Simulation  # noqa: E402
import homes as H  # noqa: E402

assert policyengine_us.__file__.startswith(tree), policyengine_us.__file__
V = ("nm_net_capital_gains_deduction", "nm_deduction_for_certain_dependents", "nm_income_tax_before_non_refundable_credits", "nm_income_tax")


def amounts(hs, year, roles=False):
    s = Simulation(situation=H.situation(hs, year, roles))
    return [[round(float(x), 4) for x in s.calculate(v, year)] for v in V]


r, hs = {}, H.homes()
for year in H.YEARS:
    r[str(year)] = amounts(hs, year)
    r[f"{year} net"] = [round(float(x), 2) for x in Simulation(situation=H.situation(hs, year)).calculate("household_net_income", year)] if year == 2024 else []
    if out.endswith("now.json"):
        r[f"{year} roles"] = amounts([h for h in hs if not h["kind"].startswith("other")], year, True)
    print("done", year, flush=True)
for name, (year, h) in H.EXAMPLES.items():
    r[name] = [x[0] for x in amounts([h], year)]
json.dump(r, open(out, "w"))
