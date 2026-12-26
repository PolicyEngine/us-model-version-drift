"""Works out the grant for made-up homes with one version of the model. argv: the version's folder, the homes, the output. Homes run together only if the same things are entered for everybody."""
import json, os, re, sys
repo, homes_file, out = sys.argv[1:4]; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import policyengine_us
from policyengine_us import Simulation
if os.environ.get("SET") == "same": from sweep_homes_nj import MONTHS, run_of, situation
else: from own_homes import MONTHS, run_of, situation
assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
homes, result = json.load(open(homes_file)), {}
for way in sorted({run_of(h) for h in homes}):
    mine = [i for i, h in enumerate(homes) if run_of(h) == way]
    for start in range(0, len(mine), 500):
        group = mine[start:start + 500]; sim = Simulation(situation=situation([homes[i] for i in group]))
        units = [int(re.match(r"h(\d+)", str(x))[1]) for x in sim.populations["spm_unit"].ids]
        months = np.stack([np.asarray(sim.calculate("nj_wfnj", m), float) for m in MONTHS], 1)
        extra = {k: np.asarray(sim.calculate(k, "2026-01"), float) for k in ("nj_wfnj_child_support", "nj_wfnj_gross_income", "nj_wfnj_eligible_unit_size") if k in sim.tax_benefit_system.variables}
        people = [tuple(map(int, re.match(r"h(\d+)p(\d+)", str(x)).groups())) for x in sim.populations["person"].ids]
        ssi = np.stack([np.asarray(sim.calculate("ssi", m), float) for m in MONTHS], 1) if way[0] == "worked out" else None; found = {}
        for k, (h, p) in enumerate(people):
            if ssi is not None: found.setdefault(h, {})[p] = [round(x) for x in ssi[k].tolist()]
        for k, u in enumerate(units):
            result[group[u]] = dict(n=homes[group[u]]["n"], months=[round(x, 3) for x in months[k].tolist()], jan={n: round(float(v[k]), 4) for n, v in extra.items()}, ssi=[found[u][p] for p in sorted(found[u])] if u in found else None)
    print(way, len(mine), "homes", flush=True)
json.dump([result[i] for i in range(len(homes))], open(out, "w"), separators=(",", ":"))
