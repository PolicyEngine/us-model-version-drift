"""sim.py <tree> <core folder> <cases.json> <out.json> <twins: 0 or 1>: in_eap for each SPM unit of every case at one tree, one case after the other."""
import gc, json, os, sys
tree, core, src, dst, twins = sys.argv[1:6]; sys.path[:0] = [core, tree]; os.chdir(tree)
from policyengine_core.simulations import SimulationBuilder
from policyengine_us import CountryTaxBenefitSystem
system = CountryTaxBenefitSystem(); out = {}; money = {}
for c in json.load(open(src)):
    if c.get("twin") and twins == "0": continue
    b = SimulationBuilder(); b.set_default_period(c["period"]); s = b.build_from_dict(system, c["input"]); s.default_calculation_period = b.default_period
    out[c["name"]] = [round(float(x), 2) for x in s.calculate("in_eap", c["period"])]
    system.simulation = None; del s, b; gc.collect()
json.dump(out, open(dst, "w")); print("done", tree, len(out), "cases", sum(map(len, out.values())), "SPM units", flush=True)
