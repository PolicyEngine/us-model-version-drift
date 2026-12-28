"""One tree: build the same households through Simulation(situation=...) and write SNAP by month to a file. Runs only on GitHub."""
import json, os, sys
CORE, TREE, JOB, OUT = sys.argv[1:5]
sys.path[:0] = [CORE, TREE]
import numpy as np
from policyengine_us import Simulation
job = json.load(open(JOB))
result = {}
for name, part in job.items():
    if name == "note": continue
    try:
        kw = {}
        if part.get("reform"): kw["reform"] = part["reform"]
        sim = Simulation(situation=part["situation"], **kw)
        y = part["year"]
        months = part.get("months") or [f"{y}-{m:02d}" for m in range(1, 13)]
        rows = {}
        for v in part.get("variables", ["snap"]):
            if v not in sim.tax_benefit_system.variables: continue
            rows[v] = [np.asarray(sim.calculate(v, m)).tolist() for m in months]
            if v == "snap_utility_allowance_type":
                rows[v] = [np.asarray(sim.calculate(v, m).decode_to_str()).tolist() for m in months]
        rows["ids"] = [str(i) for i in sim.populations["spm_unit"].ids]
        result[name] = rows
    except Exception as e:
        result[name] = {"error": f"{type(e).__name__}: {str(e)[:300]}"}
json.dump(result, open(OUT, "w"))
