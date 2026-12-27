"""Works out nd_tanf from April 2026 to December 2027 for stepfamilies with care costs with one version of the model. argv: the version's folder, the homes, the output."""
import json, os, re, sys
repo, homes_file, out = sys.argv[1:4]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); os.environ["COUNT_STATE"] = "nd"
import numpy as np
import policyengine_us
from policyengine_us import Simulation
import state_nd
from care_homes import MONTHS
from sweep_homes import entries

assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
KNOWN = policyengine_us.CountryTaxBenefitSystem().variables
ALL = [f"{y}-{m:02d}" for y in (2026, 2027) for m in range(1, 13)]
put = lambda name, v: {m: v for m in ALL} if name in state_nd.MONTHLY else {"2026": v, "2027": v}
homes, result = json.load(open(homes_file)), []
for start in range(0, len(homes), 500):
    s = {p: {} for p in ("people", "tax_units", "marital_units", "spm_units", "families", "households")}; next_id = 1
    for h, home in enumerate(homes[start:start + 500]):
        e = entries(home, next_id); next_id += len(e["people"]); names = [f"h{h}p{i}" for i in range(len(e["people"]))]
        e["spm_unit"]["nd_ccap"] = home.get("ccap", 0)
        for name, row in zip(names, e["people"]): s["people"][name] = {k: put(k, v) for k, v in row.items() if k in KNOWN}
        for entity in ("tax_unit", "marital_unit"):
            for u, members in enumerate(e[entity]): s[f"{entity}s"][f"h{h}{entity}{u}"] = {"members": [names[i] for i in members]}
        s["spm_units"][f"h{h}spm"] = {"members": names, **{k: put(k, v) for k, v in e["spm_unit"].items()}}
        s["families"][f"h{h}fam"] = {"members": names}; s["households"][f"h{h}hh"] = {"members": names, "state_code": {"2026": "ND", "2027": "ND"}}
    sim = Simulation(situation=s)
    order = np.argsort([int(re.match(r"h(\d+)", str(i))[1]) for i in sim.populations["spm_unit"].ids])
    months = np.stack([np.asarray(sim.calculate("nd_tanf", f"{y}-{m:02d}"), float)[order] for y, m in MONTHS], 1)
    result += [[round(x, 2) for x in row] for row in months.tolist()]
    print(start + len(homes[start:start + 500]), "homes", flush=True)
json.dump(result, open(out, "w"))
