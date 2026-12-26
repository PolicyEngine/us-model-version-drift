"""Works out the grants for made-up homes with one version of the model. argv: the version's folder, the homes, the output.
Homes with the same kinds of entries run together (way_of), so that every person in a run has the same entries."""
import json, os, re, sys

repo, homes_file, out = sys.argv[1:4]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import policyengine_us
from policyengine_us import Simulation
from sweep_homes_wa import MONTHS, situation, way_of

assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
homes, result, groups = json.load(open(homes_file)), {}, {}
for i, h in enumerate(homes): groups.setdefault(way_of(h), []).append(i)
for way, mine in sorted(groups.items()):
    for start in range(0, len(mine), 500):
        group = mine[start:start + 500]; sim = Simulation(situation=situation([homes[i] for i in group]))
        units = [int(re.match(r"h(\d+)", str(x))[1]) for x in sim.populations["spm_unit"].ids]
        people = [tuple(map(int, re.match(r"h(\d+)p(\d+)", str(x)).groups())) for x in sim.populations["person"].ids]
        grants = {g: np.stack([np.asarray(sim.calculate(g, m), float) for m in MONTHS], 1) for g in ("wa_tanf", "wa_sfa", "wa_rca")}
        ssi = np.stack([np.asarray(sim.calculate("ssi", m), float) for m in MONTHS], 1) if way[0] == "worked out" else None
        rows = {units[k]: dict(**{g[3:]: [round(x, 2) for x in v[k].tolist()] for g, v in grants.items()}, ssi=[] if ssi is not None else None) for k in range(len(units))}
        if ssi is not None:
            for k in sorted(range(len(people)), key=lambda k: people[k]): rows[people[k][0]]["ssi"].append([round(x, 2) for x in ssi[k].tolist()])
        for k, i in enumerate(group): result[i] = dict(n=homes[i]["n"], **rows[k])
    print(way, len(mine), "homes", flush=True)
json.dump([result[i] for i in range(len(homes))], open(out, "w"), separators=(",", ":"))
