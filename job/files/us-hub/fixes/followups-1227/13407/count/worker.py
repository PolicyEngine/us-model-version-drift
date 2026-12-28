"""One version of the model on the made-up families. Arguments: tree, core folder, output file, years."""
import json, os, re, sys, time

TREE, CORE, OUT, YEARS = sys.argv[1:5]
sys.path[:0] = [CORE, TREE, os.path.dirname(os.path.abspath(__file__))]
os.chdir(TREE)
import numpy as np
import policyengine_us
from policyengine_us import Simulation
from homes import situation
from sets import by_set

assert policyengine_us.__file__.startswith(TREE + "/"), policyengine_us.__file__
sets = by_set(); began = time.time(); got = {}
for year in map(int, YEARS.split(",")):
    got[year] = {}
    for name, homes in sets.items():
        if name == "grid" and year not in (2023, 2026):
            continue
        rows = {}
        for payee in ("blank", "entered"):
            mine = [i for i, h in enumerate(homes) if h["payee"] == payee]
            for start in range(0, len(mine), 600):
                group = mine[start:start + 600]; s = situation([homes[i] for i in group], year)
                if name == "settled":  # everybody is entered: false for the stepparent, for people on SSI and without a status
                    for g, i in enumerate(group):
                        for k, q in enumerate(homes[i]["people"]):
                            s["people"][f"h{g}p{k}"]["ms_tanf_is_assistance_unit_member"] = {f"{year}-{m:02d}": not (q["id"] == "b" or q.get("ssi") or q.get("alien")) for m in range(1, 13)}
                sim = Simulation(situation=s)
                units = [int(re.match(r"h(\d+)", str(x))[1]) for x in sim.populations["spm_unit"].ids]
                months = np.stack([np.asarray(sim.calculate("ms_tanf", f"{year}-{m:02d}"), float) for m in range(1, 13)], 1)
                for k, u in enumerate(units):
                    rows[group[u]] = [round(x, 2) for x in months[k].tolist()]
        got[year][name] = [rows[i] for i in range(len(homes))]
    print(year, {n: len(h) for n, h in sets.items()}, round(time.time() - began), "s", flush=True)
json.dump(got, open(OUT, "w"))
