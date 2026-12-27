"""Amounts of one version of the model: sim_own.py <core> <tree> <in.json> <out.npz>."""
import json, sys
sys.path[:0] = sys.argv[1:3]
import numpy as np
from policyengine_us import Simulation


def entries(p, pid, y, by_month, roles, school):
    e = {"age": {str(y): p["age"]}, "person_id": {str(y): pid}}
    for var, key in (("parent_1_id", "id1"), ("parent_2_id", "id2"), ("own_children_in_household", "own"), ("child_support_received", "support"), ("bank_account_assets", "assets")):
        if p.get(key): e[var] = {str(y): p[key]}
    if by_month:
        w = p.get("months") or [p["wages"]] * 12; at_school = p["age"] < 18 and p.get("k12", True)
        e["employment_income_before_lsr"] = {str(y): round(sum(w), 2)}
        e["tanf_gross_earned_income"] = {f"{y}-{m + 1:02d}": w[m] for m in range(12)}
        e["snap_earned_income_person"] = {f"{y}-{m + 1:02d}": 0 if at_school else w[m] for m in range(12)}
    elif p["wages"]: e["employment_income_before_lsr"] = {str(y): round(p["wages"] * 12, 2)}
    if p.get("prot"): e["ar_tea_has_protected_ssi_medicaid"] = {f"{y}-{m + 1:02d}": True for m in range(12)}
    if p["ssi"]: e["receives_ssi"] = {str(y): True}
    if roles: e["is_tax_unit_dependent"] = {str(y): bool(p.get("dep")) or p["age"] < 18}
    if school: e["is_in_k12_school"] = {str(y): 5 <= p["age"] < 18 and p.get("k12", True)}
    if p.get("cofa"): e["immigration_status"] = {str(y): "COFA_RESIDENT"}; e["years_since_us_entry"] = {str(y): 1}
    return e


block = lambda f: (f["year"], bool(f.get("by_month")), any(p.get("dep") for p in f["people"]), any(p.get("k12") is False for p in f["people"]), bool(f.get("enrolled")))


def situation(fams):
    y, by_month, roles, school, enrolled = block(fams[0]); s = {k: {} for k in ("people", "tax_units", "marital_units", "families", "spm_units", "households")}
    for h, f in enumerate(fams):
        names = [f"p{h}_{i}" for i in range(len(f["people"]))]
        for n, (i, p) in zip(names, enumerate(f["people"])): s["people"][n] = entries(p, i + 1, y, by_month, roles, school)
        for key, sets in (("tax_units", f["taxes"]), ("marital_units", f["marital"])):
            for u, who in enumerate(sets): s[key][f"{key[0]}{h}_{u}"] = {"members": [names[i] for i in who]}
        s["families"][f"f{h}"] = {"members": names}; s["households"][f"h{h}"] = {"members": names, "state_code": {str(y): "AR"}}
        s["spm_units"][f"s{h}"] = {"members": names, **({"is_tanf_enrolled": {f"{y}-{m + 1:02d}": True for m in range(12)}} if enrolled else {})}
    return s


fams = json.load(open(sys.argv[3])); out = np.zeros((2, len(fams), 12)); blocks = {}
for i, f in enumerate(fams): blocks.setdefault(block(f), []).append(i)
for idx in blocks.values():
    sim = Simulation(situation=situation([fams[i] for i in idx]))
    for v, var in enumerate(("ar_tea", "snap")):
        for m in range(12): out[v, idx, m] = np.asarray(sim.calculate(var, f"{fams[idx[0]]['year']}-{m + 1:02d}")).astype(float)
np.savez(sys.argv[4], out=out)
