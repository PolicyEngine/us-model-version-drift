"""Works out the grant for made-up homes with one version of the model. argv: the version's folder, the homes, the output, the grant's name.
Homes run together only if the same things are entered for everybody (policyengine-core#810): see run_of."""
import json, os, re, sys

repo, homes_file, out, grant = sys.argv[1:5]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import policyengine_us
from policyengine_us import Simulation
from sweep_homes_nj import MONTHS, run_of, situation

assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
homes, result = json.load(open(homes_file)), {}
for way in sorted({run_of(h) for h in homes}):
    mine = [i for i, h in enumerate(homes) if run_of(h) == way]
    for start in range(0, len(mine), 500):
        group = mine[start:start + 500]; sim = Simulation(situation=situation([homes[i] for i in group]))
        units = [int(re.match(r"h(\d+)", str(x))[1]) for x in sim.populations["spm_unit"].ids]
        people = [tuple(map(int, re.match(r"h(\d+)p(\d+)", str(x)).groups())) for x in sim.populations["person"].ids]
        get = lambda name, m: np.asarray(sim.calculate(name, m), float)
        months = np.stack([get(grant, m) for m in MONTHS], 1)
        more = {f"{short}{m[-2:]}": get(name, m) for m in ("2026-01", "2026-07") for short, name in dict(size="nj_wfnj_eligible_unit_size", counts="nj_wfnj_countable_income", deemed="nj_wfnj_deemed_income").items()}
        inside, gives = get("nj_wfnj_unit_member", "2026-01"), get("nj_wfnj_deeming_parent", "2026-01")
        couple = np.asarray(sim.populations["marital_unit"].members_entity_id); dependent = np.asarray(sim.calculate("is_tax_unit_dependent", "2026"), float)
        ssi = np.stack([get("ssi", m) for m in MONTHS], 1) if way[0] == "worked out" else None
        rows = {units[k]: dict(months=[round(x, 2) for x in months[k].tolist()], **{n: round(float(v[k]), 2) for n, v in more.items()}, inside=[], gives=[], couple=[], dependent=[], ssi=[] if ssi is not None else None) for k in range(len(units))}
        for k in sorted(range(len(people)), key=lambda k: people[k]):
            row = rows[people[k][0]]; row["inside"].append(int(inside[k])); row["gives"].append(int(gives[k])); row["couple"].append(int(couple[k])); row["dependent"].append(int(dependent[k]))
            if ssi is not None: row["ssi"].append([round(x) for x in ssi[k].tolist()])
        for row in rows.values():
            first = min(row["couple"]); row["couple"] = [c - first for c in row["couple"]]
        for k, i in enumerate(group): result[i] = dict(n=homes[i]["n"], **rows[k])
    print(way, len(mine), "homes", flush=True)
json.dump([result[i] for i in range(len(homes))], open(out, "w"), separators=(",", ":"))
