"""worker.py <tree> <core> <homes.json.gz> <out.json>: the grant of every home in one version of the model, added up over the home's SPM units."""
import sys, json, gzip, collections, os
TREE, CORE, HOMES, OUT = sys.argv[1:5]; sys.path[:0] = [CORE, TREE, os.path.dirname(os.path.abspath(__file__))]; os.chdir(TREE)
import numpy as np
from policyengine_us import CountryTaxBenefitSystem
from policyengine_core.simulations.simulation_builder import SimulationBuilder
from draw import situation
H = json.load(gzip.open(HOMES, "rt")); system = CountryTaxBenefitSystem(); out = [None] * len(H); G = collections.defaultdict(list)
for i, h in enumerate(H): G[h["set"], h["mu"], h["dep"]].append(i)
for (name, mu, dep), rows in G.items():
    for part in range(0, len(rows), 6000):
        some = rows[part:part + 6000]; b = SimulationBuilder(); b.set_default_period("2026-04")
        S = situation([(i, H[i]["F"]) for i in some], mu, dep); ids = list(S["spm_units"]); sim = b.build_from_dict(system, S)
        got = sim.calculate("fl_tca", "2026-04"); assert len(got) == len(ids)
        total = collections.Counter()
        for k, v in zip(ids, np.asarray(got)): total[int(str(k)[1:].split("_")[0])] += float(v)
        for i in some: out[i] = total[i]
json.dump(out, open(OUT, "w")); print(TREE, "done", len(H), flush=True)
