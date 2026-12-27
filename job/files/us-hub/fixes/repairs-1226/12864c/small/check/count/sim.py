"""sim.py <tree> <core folder> <cases.json> <out.json>: in_eap, one case after the other."""
import gc, json, os, sys
tree, core, src, dst = sys.argv[1:5]; sys.path[:0] = [core, tree]; os.chdir(tree)
from policyengine_core.simulations import SimulationBuilder
from policyengine_us import CountryTaxBenefitSystem
system = CountryTaxBenefitSystem(); out = {}
for c in json.load(open(src)):
    b = SimulationBuilder(); b.set_default_period(c["period"]); s = b.build_from_dict(system, c["input"]); s.default_calculation_period = b.default_period
    out[c["name"]] = {v: [round(float(x), 2) for x in s.calculate(v, c["period"])] for v in V} if (V := sys.argv[5:]) else [round(float(x), 2) for x in s.calculate("in_eap", c["period"])]
    system.simulation = None; del s, b; gc.collect()
json.dump(out, open(dst, "w")); print("done", tree, len(out), flush=True)
