"""The grants of the made-up homes with one version of the model. argv: the version's folder, the output, whether it has the new flag."""
import json, os, re, sys
repo, out, flag = sys.argv[1:4]
import numpy as np
import policyengine_us
from policyengine_us import Simulation
from made_homes import MONTHS, everything, situation
assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
homes, result = everything(), {}
for way in ("entered", "worked out"):
    mine = [i for i, h in enumerate(homes) if h["entered"]["ssi"] == way]
    for start in range(0, len(mine), 1000):
        group = mine[start:start + 1000]; sim = Simulation(situation=situation([homes[i] for i in group]))
        units = [int(re.match(r"h(\d+)", str(x))[1]) for x in sim.populations["spm_unit"].ids]
        months = np.stack([np.asarray(sim.calculate("ms_tanf", m), float) for m in MONTHS], 1)
        is_open = np.stack([np.asarray(sim.calculate("ms_tanf_case_is_unsettled", m), bool) for m in MONTHS], 1) if flag == "yes" else np.zeros_like(months)
        rows = {units[k]: dict(g=[round(x, 2) for x in months[k].tolist()], open=[int(x) for x in is_open[k]], ssi=None) for k in range(len(units))}
        if way == "worked out":
            people = [tuple(map(int, re.match(r"h(\d+)p(\d+)", str(x)).groups())) for x in sim.populations["person"].ids]; ssi = np.stack([np.asarray(sim.calculate("ssi", m), float) for m in MONTHS], 1)
            for k in sorted(range(len(people)), key=lambda k: people[k]): rows[people[k][0]]["ssi"] = (rows[people[k][0]]["ssi"] or []) + [[round(x, 2) for x in ssi[k].tolist()]]
        for k, i in enumerate(group): result[i] = rows[k]
    print(way, len(mine), flush=True)
json.dump([result[i] for i in range(len(homes))], open(out, "w"))
