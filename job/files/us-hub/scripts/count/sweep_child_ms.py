"""Works out the grant for made-up homes with one version of the model. argv: the version's folder, the homes, the output, the grant's name.
Homes where somebody enters SSI and homes where the model works it out run apart, so that every person in a run has the same entries."""
import json, os, re, sys

repo, homes_file, out, grant = sys.argv[1:5]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import policyengine_us
from policyengine_us import Simulation
from sweep_homes_ms import MONTHS, situation

assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
homes, result = json.load(open(homes_file)), {}
for way in ("entered", "worked out"):
    mine = [i for i, h in enumerate(homes) if h["entered"]["ssi"] == way]
    for start in range(0, len(mine), 500):
        group = mine[start:start + 500]; sim = Simulation(situation=situation([homes[i] for i in group]))
        units = [int(re.match(r"h(\d+)", str(x))[1]) for x in sim.populations["spm_unit"].ids]
        people = [tuple(map(int, re.match(r"h(\d+)p(\d+)", str(x)).groups())) for x in sim.populations["person"].ids]
        months = np.stack([np.asarray(sim.calculate(grant, m), float) for m in MONTHS], 1)
        size, need = (np.asarray(sim.calculate(n, "2026-01"), float) for n in ("ms_tanf_assistance_unit_size", "ms_tanf_need_standard"))
        inside = np.asarray(sim.calculate("ms_tanf_is_assistance_unit_member", "2026-01"), bool)
        ssi = np.stack([np.asarray(sim.calculate("ssi", m), float) for m in MONTHS], 1) if way == "worked out" else None
        rows = {units[k]: dict(months=[round(x, 2) for x in months[k].tolist()], size=int(size[k]), inside=[], ssi=[] if ssi is not None else None) for k in range(len(units))}
        for k in sorted(range(len(people)), key=lambda k: people[k]):
            row = rows[people[k][0]]; row["inside"].append(int(inside[k]))
            if ssi is not None: row["ssi"].append([round(x, 2) for x in ssi[k].tolist()])
        for k, i in enumerate(group): result[i] = dict(n=homes[i]["n"], **rows[k])
    print(way, len(mine), "homes", flush=True)
json.dump([result[i] for i in range(len(homes))], open(out, "w"))
