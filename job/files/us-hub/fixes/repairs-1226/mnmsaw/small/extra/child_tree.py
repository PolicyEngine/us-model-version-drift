"""child_tree.py <folder with policyengine_us> <output> : homeless blind children with a parent who has income, one simulation a year, and a few named ones."""
import json, pathlib, sys
sys.path[:0] = [sys.argv[1], str(pathlib.Path(__file__).resolve().parent)]
import draw
import policyengine_us
from policyengine_us import Simulation
assert policyengine_us.__file__.startswith(sys.argv[1]), policyengine_us.__file__
out = []
for y in draw.YEARS:
    fs = draw.families(y); s = {k: {} for k in ("people", "marital_units", "tax_units", "families", "spm_units", "households")}
    for i, f in enumerate(fs):
        p, c = f"p{i}", f"c{i}"
        s["people"][p] = {"age": {y: 40}, "own_children_in_household": {y: 1}, "employment_income": {y: 12 * f["wages"]}, "social_security_survivors": {y: 12 * f["benefits"]}}
        s["people"][c] = {"age": {y: f["age"]}, "is_blind": {y: True}}
        s["marital_units"] |= {p: {"members": [p]}, c: {"members": [c]}}
        for k in ("tax_units", "families", "spm_units"): s[k][f"u{i}"] = {"members": [p, c]}
        s["households"][f"u{i}"] = {"members": [p, c], "state_code": {y: "MN"}, "is_homeless": {y: f["homeless"]}}
    sim = Simulation(situation=s); assert list(sim.calculate("age", y)[1::2]) == [f["age"] for f in fs]
    aid, ssi = sim.calculate("mn_msa_person", y), sim.calculate("ssi", y)
    out.append([y, [round(float(a), 2) for a in aid[1::2]], [round(float(a), 2) for a in ssi[1::2]], [round(float(a), 2) for a in aid[0::2]]])
pathlib.Path(sys.argv[2]).write_text(json.dumps(out)); print("done", len(out), flush=True)
