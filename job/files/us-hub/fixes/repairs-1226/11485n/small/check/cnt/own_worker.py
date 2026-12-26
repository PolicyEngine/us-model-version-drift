"""own_worker.py <tree> <core> <homes.json> <out.json>: Florida's grant of every home in one version, added up over the home's SPM units."""
import sys, json, os, collections
TREE, CORE, HOMES, OUT = sys.argv[1:5]; sys.path[:0] = [CORE, TREE]; os.chdir(TREE)
import numpy as np
from policyengine_us import CountryTaxBenefitSystem
from policyengine_core.simulations.simulation_builder import SimulationBuilder
H = json.load(open(HOMES)); system = CountryTaxBenefitSystem(); out = []
for part in range(0, len(H), 3000):
    S = dict(people={}, tax_units={}, spm_units={}, households={})
    for i, h in enumerate(H[part:part + 3000], part):
        nm = lambda n: f"f{i}_{n}"
        for n, e in h["people"].items(): S["people"][nm(n)] = e
        for j, u in enumerate(h["tax"]): S["tax_units"][f"t{i}_{j}"] = {"members": [nm(n) for n in u]}
        for j, u in enumerate(h["spm"]): S["spm_units"][f"s{i}_{j}"] = {"members": [nm(n) for n in u]}
        S["households"][f"h{i}"] = {"members": [nm(n) for n in h["people"]], "state_code": {"2026": "FL"}}
    b = SimulationBuilder(); b.set_default_period("2026-04"); sim = b.build_from_dict(system, S)
    got = np.asarray(sim.calculate("fl_tca", "2026-04")); total = collections.Counter()
    for k, v in zip(S["spm_units"], got): total[int(k[1:].split("_")[0])] += float(v)
    out += [total[i] for i in range(part, min(part + 3000, len(H)))]
json.dump(out, open(OUT, "w")); print(TREE, "done", len(out), flush=True)
