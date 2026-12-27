"""The named households one by one with one version of the model. argv: the version's folder, trial.json, probe.yaml or -, the output."""
import json, sys
repo, trial, probe, out = sys.argv[1:5]
import numpy as np
import policyengine_us
from policyengine_us import Simulation
assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
def amounts(case, var, months):
    try:
        sim = Simulation(situation=case["input"]); return {m: round(float(np.asarray(sim.calculate(var, m), float).sum()), 2) for m in months}
    except Exception as e: return f"{type(e).__name__}: {str(e)[:110]}"
got = [amounts(x["case"], x["var"], list(x["now"])) for x in json.load(open(trial))]; old = []
if probe != "-":
    for c in json.load(open(probe)):
        for var, want in c["output"].items():
            want = want if isinstance(want, dict) else {c["period"]: want}
            if isinstance(next(iter(want.values())), (bool, list, str)): continue
            old.append([c["name"], var, want, amounts(c, var, list(want))])
json.dump([got, old], open(out, "w"))
