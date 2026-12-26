"""Works out the grant for made-up homes with one version of the model. argv: the version's folder, the homes, the output, the grant's name."""
import json, os, re, sys

repo, homes_file, out, grant = sys.argv[1:5]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import policyengine_us
from policyengine_us import Simulation
from sweep_homes import MONTHS, situation, state_module

assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
EXTRA = state_module().EXTRA
KNOWN = policyengine_us.CountryTaxBenefitSystem().variables
homes, result = json.load(open(homes_file)), []
for start in range(0, len(homes), 500):
    group = homes[start:start + 500]; s = situation(group)
    for person in s["people"].values():  # an input that this version doesn't have yet
        for name in [k for k in person if k not in KNOWN]:
            del person[name]
    sim = Simulation(situation=s)
    order = np.argsort([int(re.match(r"h(\d+)", str(i))[1]) for i in sim.populations["spm_unit"].ids])
    get = lambda name, month: np.asarray(sim.calculate(name, month), float)[order]
    months = np.stack([get(grant, m) for m in MONTHS], 1); extra = {f"{n}@{m}": get(n, m) for n in EXTRA for m in ("2026-01", "2026-04")}
    result += [dict(n=h["n"], months=[round(x, 2) for x in months[i].tolist()], **{k: round(float(v[i]), 2) for k, v in extra.items()}) for i, h in enumerate(group)]
    print(start + len(group), "homes", flush=True)
json.dump(result, open(out, "w"))
