"""The grants of the homes with one version of the model. argv: the version's folder, the homes, the output."""
import json, os, re, sys
repo, homes_file, out = sys.argv[1:4]; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import policyengine_us
from policyengine_us import Simulation
from x_homes import situation, way
assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
homes, result, groups = json.load(open(homes_file)), {}, {}
for i, h in enumerate(homes): groups.setdefault(way(h), []).append(i)
for w, mine in sorted(groups.items()):
    year = w[1]; months = {2026: (1, 11), 2024: (7, 8), 2023: (11,)}[year]
    for start in range(0, len(mine), 500):
        group = mine[start:start + 500]; sim = Simulation(situation=situation([homes[i] for i in group], year))
        units = [int(re.match(r"h(\d+)", str(x))[1]) for x in sim.populations["spm_unit"].ids]; people = [tuple(map(int, re.match(r"h(\d+)p(\d+)", str(x)).groups())) for x in sim.populations["person"].ids]
        got = {g: {m: np.asarray(sim.calculate(g, f"{year}-{m:02d}"), float) for m in months} for g in ("wa_tanf", "wa_sfa", "wa_rca")}
        rows = {units[k]: {g[3:]: {m: round(float(v[m][k]), 2) for m in months} for g, v in got.items()} for k in range(len(units))}
        if w[2] == "worked out":
            ssi = {m: np.asarray(sim.calculate("ssi", f"{year}-{m:02d}"), float) for m in months}
            for k in sorted(range(len(people)), key=lambda k: people[k]): rows[people[k][0]].setdefault("ssi", []).append({m: round(float(ssi[m][k]), 2) for m in months})
        for k, i in enumerate(group): result[i] = dict(n=homes[i]["n"], **rows[k])
    print(w, len(mine), flush=True)
json.dump([result[i] for i in range(len(homes))], open(out, "w"), separators=(",", ":"))
