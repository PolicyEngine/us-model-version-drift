"""yamlcases.py <tree> <core> <yaml file> <out.json> <names.json>: the cases of one file whose names are listed (or all), worked out in one version of the model."""
import sys, json, os
TREE, CORE, FILE, OUT, NAMES = sys.argv[1:6]; sys.path[:0] = [CORE, TREE]; os.chdir(TREE)
import numpy as np, yaml
from policyengine_us import CountryTaxBenefitSystem
from policyengine_core.simulations.simulation_builder import SimulationBuilder
names = json.load(open(NAMES)); system = CountryTaxBenefitSystem(); out = {}
for c in yaml.safe_load(open(FILE)):
    if names and c["name"] not in names: continue
    if "fl_tca" not in (c.get("output") or {}) or "people" not in c["input"]: continue
    b = SimulationBuilder(); b.set_default_period(str(c["period"]))
    I = {k: {n: {q: ({str(p): w for p, w in v.items()} if isinstance(v, dict) else v) for q, v in e.items()} for n, e in u.items()} for k, u in c["input"].items()}
    if any(q not in system.variables and q != "members" for u in I.values() for e in u.values() for q in e): out[c["name"]] = "an entry isn't in this version"; continue
    try: out[c["name"]] = [round(float(x), 2) for x in np.asarray(b.build_from_dict(system, I).calculate("fl_tca", str(c["period"])))]
    except Exception as e: out[c["name"]] = f"{type(e).__name__}: {str(e)[:200]}"
json.dump(out, open(OUT, "w")); print(TREE, len(out), flush=True)
