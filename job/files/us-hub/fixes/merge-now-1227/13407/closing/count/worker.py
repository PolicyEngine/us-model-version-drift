"""One version of the model on the made-up families. Arguments: tree, core folder, output file, years."""
import json, os, re, sys, time

TREE, CORE, OUT, YEARS = sys.argv[1:5]
sys.path[:0] = [CORE, TREE, os.path.dirname(os.path.abspath(__file__))]
os.chdir(TREE)
import numpy as np
import policyengine_us
from policyengine_us import Simulation
from homes import by_hand, draw, situation

assert policyengine_us.__file__.startswith(TREE + "/"), policyengine_us.__file__
homes = [h for h, _, _ in by_hand()] + draw(); began = time.time(); got = {}
for year in map(int, YEARS.split(",")):
    rows = {}
    for payee in ("blank", "entered"):
        mine = [i for i, h in enumerate(homes) if h["payee"] == payee]
        for start in range(0, len(mine), 600):
            group = mine[start:start + 600]; sim = Simulation(situation=situation([homes[i] for i in group], year))
            units = [int(re.match(r"h(\d+)", str(x))[1]) for x in sim.populations["spm_unit"].ids]
            months = np.stack([np.asarray(sim.calculate("ms_tanf", f"{year}-{m:02d}"), float) for m in range(1, 13)], 1)
            for k, u in enumerate(units):
                rows[group[u]] = [round(x, 2) for x in months[k].tolist()]
    got[year] = [rows[i] for i in range(len(homes))]
    print(year, len(homes), "families", round(time.time() - began), "s", flush=True)
json.dump(got, open(OUT, "w"))
