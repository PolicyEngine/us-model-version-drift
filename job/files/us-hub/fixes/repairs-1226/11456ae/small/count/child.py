"""child.py <set> <model folder> <homes.json> <out.json>: twelve monthly grants for each home."""
import json, os, re, sys
kind, repo, homes_file, out = sys.argv[1:5]
import numpy as np
import policyengine_us
from policyengine_us import Simulation
assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
M = [f"2026-{m:02d}" for m in range(1, 13)]
if kind == "yaml":  # the cases of a YAML file, without their expected amounts
    import yaml
    found = {}
    for case in yaml.safe_load(open(homes_file)):
        when = str(case["period"]); put = lambda v: v if isinstance(v, dict) else {when: v}
        made = {plural: {i: {k: v if k == "members" else {str(p): x for p, x in put(v).items()} for k, v in e.items()} for i, e in rows.items()} for plural, rows in case["input"].items()}
        try:
            sim = Simulation(situation=made); got = np.stack([np.asarray(sim.calculate("nj_wfnj", m), float) for m in M], 1)
            found[case["name"]] = [[round(float(x), 2) for x in (row[0], row[6], row.sum())] for row in got]
        except Exception as e: found[case["name"]] = [str(e)[:150]]
    json.dump(found, open(out, "w")); sys.exit()
if kind == "same": from sweep_homes_nj import run_of, situation
elif kind in ("months", "returns"): from new_homes import run_of, situation
else: from own_homes import run_of, situation
homes, result = json.load(open(homes_file)), {}
for way in sorted({run_of(h) for h in homes}):
    mine = [i for i, h in enumerate(homes) if run_of(h) == way]
    for start in range(0, len(mine), 500):
        group = mine[start:start + 500]; sim = Simulation(situation=situation([homes[i] for i in group]))
        units = [int(re.match(r"h(\d+)", str(x))[1]) for x in sim.populations["spm_unit"].ids]
        months = np.stack([np.asarray(sim.calculate("nj_wfnj", m), float) for m in M], 1)
        for k, u in enumerate(units): result[group[u]] = [round(x, 3) for x in months[k].tolist()]
json.dump([result[i] for i in range(len(homes))], open(out, "w"))
