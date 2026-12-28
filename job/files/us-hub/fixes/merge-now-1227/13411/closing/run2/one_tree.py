"""one_tree.py <tree> <core> <out>: the WFNJ grants of the made-up homes and the examples with this tree's rules."""
import json, os, pathlib, sys

tree, core, out = sys.argv[1:4]
sys.path[:0] = [core, tree, str(pathlib.Path(__file__).resolve().parent)]
os.chdir(tree)
import policyengine_us  # noqa: E402
from policyengine_us import Simulation  # noqa: E402
import homes as H  # noqa: E402

assert policyengine_us.__file__.startswith(tree), policyengine_us.__file__
r, hs = {}, list(enumerate(H.homes()))
for year in (2018, 2026):
    for v in ("nj_wfnj", "snap", "household_net_income"):
        r[f"{v} {year}"] = [None] * len(hs)
    for entries in (True, False):
        group = [(j, h) for j, h in hs if h["entries"] == entries]
        s = Simulation(situation=H.situation(group, year, entries))
        months = [s.calculate("nj_wfnj", f"{year}-{m:02}") for m in range(1, 13)]
        more = {v: s.calculate(v, year) for v in ("snap", "household_net_income")}
        for i, (j, _) in enumerate(group):
            r[f"nj_wfnj {year}"][j] = [round(float(m[i]), 4) for m in months]
            for v in more:
                r[f"{v} {year}"][j] = round(float(more[v][i]), 2)
for name in H.EXAMPLES:
    year, situation = H.example(name)
    s = Simulation(situation=situation)
    r[name] = [sum(float(s.calculate("nj_wfnj", f"{year}-{m:02}")[0]) for m in range(1, 13)), float(s.calculate("snap", year)[0]), float(s.calculate("household_net_income", year)[0])]
json.dump(r, open(out, "w"))
