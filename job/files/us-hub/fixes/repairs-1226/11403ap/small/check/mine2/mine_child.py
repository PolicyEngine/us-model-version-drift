"""argv: the model's folder, the sets, the output. nd_tanf for the twelve months of 2026, one simulation for each set of homes (at most 500)."""
import json, re, sys
repo, sets_file, out = sys.argv[1:4]
import numpy as np, policyengine_us
from policyengine_us import Simulation
assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
KNOWN = policyengine_us.CountryTaxBenefitSystem().variables; result = {}
for name, homes in json.load(open(sets_file)).items():
    result[name] = []
    for start in range(0, len(homes), 500):
        s = {x: {} for x in ("people", "tax_units", "marital_units", "spm_units", "families", "households")}; n = 0
        for h, e in enumerate(homes[start:start + 500]):
            names = [f"h{h}p{i}" for i in range(len(e["people"]))]
            for who, row in zip(names, e["people"]):
                row = {k: dict(v) for k, v in row.items() if k in KNOWN}
                for k in ("person_id", "parent_1_id", "parent_2_id"): v = row[k]["2026"]; row[k] = {"2026": v and v + n}
                s["people"][who] = row
            n += 100
            for entity in ("tax_unit", "marital_unit"):
                for u, members in enumerate(e[entity]): s[f"{entity}s"][f"h{h}{entity}{u}"] = {"members": [names[i] for i in members]}
            s["spm_units"][f"h{h}spm"] = {"members": names, **e["spm_unit"]}; s["families"][f"h{h}fam"] = {"members": names}; s["households"][f"h{h}hh"] = {"members": names, "state_code": {"2026": "ND"}}
        sim = Simulation(situation=s); order = np.argsort([int(re.match(r"h(\d+)", str(i))[1]) for i in sim.populations["spm_unit"].ids])
        result[name] += [[round(x, 2) for x in r] for r in np.stack([np.asarray(sim.calculate("nd_tanf", f"2026-{m:02d}"), float)[order] for m in range(1, 13)], 1).tolist()]
json.dump(result, open(out, "w")); print("sets", len(result), flush=True)
