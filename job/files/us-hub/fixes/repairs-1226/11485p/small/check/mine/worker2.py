"""worker2.py <tree> <core> <homes> <out>: each home's grant in April 2026, added up over its SPM units."""
import json, os, sys
TREE, CORE, IN, OUT = sys.argv[1:5]; sys.path[:0] = [CORE, TREE, os.path.dirname(os.path.abspath(__file__))]; os.chdir(TREE)
import numpy as np
from homes import situation as plain
def situation(rows):
    S = plain(rows)
    for k, h in rows:
        if h.get("dep"): S["people"][f"p{k}_{h['dep']}"]["is_tax_unit_dependent"] = {"2026": True}
    return S
from policyengine_core.simulations.simulation_builder import SimulationBuilder
from policyengine_us import CountryTaxBenefitSystem
H = json.load(open(IN)); system = CountryTaxBenefitSystem(); out = [0.0] * len(H)
for mu in (True, False):
    rows = [(i, h) for i, h in enumerate(H) if h["mu"] == mu]
    for a in range(0, len(rows), 5000):
        S = situation(rows[a:a + 5000]); b = SimulationBuilder(); b.set_default_period("2026-04"); sim = b.build_from_dict(system, S)
        got = np.asarray(sim.calculate("fl_tca", "2026-04")); assert len(got) == len(S["spm_units"])
        for k, v in zip(S["spm_units"], got): out[int(k[1:].split("_")[0])] += float(v)
json.dump(out, open(OUT, "w"))
