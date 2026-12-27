"""cases.py <tree> <core> <out.json> <yaml files>: every case's grants in one version of the model."""
import json, os, sys
TREE, CORE, OUT, *FILES = sys.argv[1:]; sys.path[:0] = [CORE, TREE]; os.chdir(TREE)
import numpy as np, yaml
from policyengine_core.simulations.simulation_builder import SimulationBuilder
from policyengine_us import CountryTaxBenefitSystem
system = CountryTaxBenefitSystem(); out = {}
for f in FILES:
    for c in yaml.safe_load(open(f)):
        I = {k: {n: {q: ({str(p): w for p, w in v.items()} if isinstance(v, dict) else v) for q, v in e.items()} for n, e in u.items()} for k, u in c["input"].items()}
        if any(q not in system.variables and q != "members" for u in I.values() for e in u.values() for q in e): out[c["name"]] = "an entry isn't in this version"; continue
        b = SimulationBuilder(); b.set_default_period(str(c["period"])); sim = b.build_from_dict(system, I)
        out[c["name"]] = [round(float(x), 2) for x in np.asarray(sim.calculate("fl_tca", str(c["period"])))]
json.dump(out, open(OUT, "w"))
