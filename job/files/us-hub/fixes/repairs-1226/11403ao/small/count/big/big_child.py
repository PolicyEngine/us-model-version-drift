"""nd_tanf for the twelve months of YEAR for the made-up homes with one version of the model. argv: the version's folder, the homes, the output."""
import json, os, re, sys
repo, homes_file, out = sys.argv[1:4]; Y = os.environ.get("YEAR", "2026")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); os.environ["COUNT_STATE"] = "nd"
import numpy as np, policyengine_us
from policyengine_us import Simulation
import state_nd
from sweep_homes import entries
assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
KNOWN = policyengine_us.CountryTaxBenefitSystem().variables; ALL = [f"{Y}-{m:02d}" for m in range(1, 13)]
put = lambda name, v: {m: v for m in ALL} if name in state_nd.MONTHLY else {Y: v}
homes, result = json.load(open(homes_file)), []
for start in range(0, len(homes), 1000):
    s = {p: {} for p in ("people", "tax_units", "marital_units", "spm_units", "families", "households")}; next_id = 1
    for h, home in enumerate(homes[start:start + 1000]):
        e = entries(home, next_id); next_id += len(e["people"]); names = [f"h{h}p{i}" for i in range(len(e["people"]))]
        for name, row in zip(names, e["people"]): s["people"][name] = {k: put(k, v) for k, v in row.items() if k in KNOWN}
        for entity in ("tax_unit", "marital_unit"):
            for u, members in enumerate(e[entity]): s[f"{entity}s"][f"h{h}{entity}{u}"] = {"members": [names[i] for i in members]}
        s["spm_units"][f"h{h}spm"] = {"members": names, **{k: put(k, v) for k, v in e["spm_unit"].items()}}
        s["families"][f"h{h}fam"] = {"members": names}; s["households"][f"h{h}hh"] = {"members": names, "state_code": {Y: "ND"}}
    sim = Simulation(situation=s); order = np.argsort([int(re.match(r"h(\d+)", str(i))[1]) for i in sim.populations["spm_unit"].ids])
    result += [[round(x, 2) for x in row] for row in np.stack([np.asarray(sim.calculate("nd_tanf", m), float)[order] for m in ALL], 1).tolist()]
json.dump(result, open(out, "w")); print(len(result), "homes")
