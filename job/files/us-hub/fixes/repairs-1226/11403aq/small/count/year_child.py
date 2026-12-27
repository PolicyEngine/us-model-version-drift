"""nd_tanf for the twelve months of 2026 for the entered rows with one version of the model. argv: the version's folder, the entries, the output."""
import json, os, re, sys
Y = os.environ.get("YEAR", "2026")
repo, rows_file, out = sys.argv[1:4]
import numpy as np, policyengine_us
from policyengine_us import Simulation
assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
KNOWN = policyengine_us.CountryTaxBenefitSystem().variables
sets, result = json.load(open(rows_file)), {}
for name, homes in sets.items():
    result[name] = []
    for start in range(0, len(homes), 500):
        s = {p: {} for p in ("people", "tax_units", "marital_units", "spm_units", "families", "households")}
        for h, e in enumerate(homes[start:start + 500]):
            names = [f"h{h}p{i}" for i in range(len(e["people"]))]
            for who, row in zip(names, e["people"]): s["people"][who] = {k: v for k, v in row.items() if k in KNOWN}
            for entity in ("tax_unit", "marital_unit"):
                for u, members in enumerate(e[entity]): s[f"{entity}s"][f"h{h}{entity}{u}"] = {"members": [names[i] for i in members]}
            s["spm_units"][f"h{h}spm"] = {"members": names, **e["spm_unit"]}; s["families"][f"h{h}fam"] = {"members": names}; s["households"][f"h{h}hh"] = {"members": names, "state_code": {Y: "ND"}}
        sim = Simulation(situation=s); order = np.argsort([int(re.match(r"h(\d+)", str(i))[1]) for i in sim.populations["spm_unit"].ids])
        result[name] += [[round(x, 2) for x in r] for r in np.stack([np.asarray(sim.calculate("nd_tanf", f"{Y}-{m:02d}"), float)[order] for m in range(1, 13)], 1).tolist()]
    print(name, len(homes), flush=True)
json.dump(result, open(out, "w"))
