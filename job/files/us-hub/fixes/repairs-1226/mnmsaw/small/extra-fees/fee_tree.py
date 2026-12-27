"""fee_tree.py <folder with policyengine_us> <output>"""
import json, pathlib, sys
sys.path[:0] = [sys.argv[1], str(pathlib.Path(__file__).resolve().parent)]
import fee_draw as draw
import policyengine_us
from policyengine_us import Simulation
assert policyengine_us.__file__.startswith(sys.argv[1]), policyengine_us.__file__
out = []
for y in draw.ONE:
    s = {k: {} for k in ("people", "marital_units", "tax_units", "families", "spm_units", "households")}; who = []
    def home(name, people, couples):
        s["people"] |= people; ids = list(people); who.extend(ids)
        for j, m in enumerate(couples): s["marital_units"][f"{name}m{j}"] = {"members": m}
        for k in ("tax_units", "families", "spm_units"): s[k][name] = {"members": ids}
        s["households"][name] = {"members": ids, "state_code": {y: "MN"}, "is_homeless": {y: True}}
    for i, f in enumerate(draw.children(y)):
        p, c = f"p{i}", f"c{i}"
        home(f"child{i}", {p: {"age": {y: 40}, "own_children_in_household": {y: 1}, "employment_income": {y: 12 * f["wages"]}}, c: {"age": {y: 10}, "is_blind": {y: True}} | {fee: {f"{y}-{m:02}": True for m in range(1, 13)} for fee in f["fees"]}}, [[p], [c]])
    for i, f in enumerate(draw.couples(y)):
        a, b, g = f"a{i}", f"b{i}", f"g{i}"
        home(f"couple{i}", {a: {"age": {y: f["age"]}, "social_security_retirement": {y: 12 * f["ss"]}}, b: {"age": {y: 60}, "employment_income": {y: 12 * f["wages"]}, "taxable_pension_income": {y: 12 * f["pension"]}}, g: {"age": {y: 30}}}, [[a, b], [g]])
    sim = Simulation(situation=s); aid, ssi = sim.calculate("mn_msa_person", y), sim.calculate("ssi", y); assert len(aid) == len(who)
    out.append([y, {n: [round(float(v), 2), round(float(w), 2)] for n, v, w in zip(who, aid, ssi)}])
pathlib.Path(sys.argv[2]).write_text(json.dumps(out)); print("done", len(out), flush=True)
