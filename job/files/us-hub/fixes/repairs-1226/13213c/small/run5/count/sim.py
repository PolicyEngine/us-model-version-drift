"""Amounts of one version of the model for the homes in a file: sim.py <core> <tree> <in.json> <out.npz>. early.py asks for the years before 2013."""
import json, sys
sys.path[:0] = sys.argv[1:3]
import numpy as np
from policyengine_us import Simulation


def entries(p, pid, year, by_month, roles, school_given):
    e = {"age": {str(year): p["age"]}, "person_id": {str(year): pid}}
    for key, field in (("parent_1_id", "id1"), ("parent_2_id", "id2"), ("own_children_in_household", "own"), ("child_support_received", "support"), ("bank_account_assets", "assets")):
        if p.get(field): e[key] = {str(year): p[field]}
    if by_month:
        w = p.get("months") or [p["wages"]] * 12; school = p["age"] < 18 and p.get("k12", True)
        e["employment_income_before_lsr"] = {str(year): round(sum(w), 2)}
        e["tanf_gross_earned_income"] = {f"{year}-{m + 1:02d}": w[m] for m in range(12)}
        e["snap_earned_income_person"] = {f"{year}-{m + 1:02d}": 0 if school else w[m] for m in range(12)}
    elif p["wages"]: e["employment_income_before_lsr"] = {str(year): round(p["wages"] * 12, 2)}
    if p.get("prot"): e["ar_tea_has_protected_ssi_medicaid"] = {f"{year}-{m + 1:02d}": True for m in range(12)}
    if p["ssi"]: e["receives_ssi"] = {str(year): True}
    # An input for some people gives the default to everybody else in the simulation, so enter it for all or for nobody.
    if roles: e["is_tax_unit_dependent"] = {str(year): bool(p.get("dep")) or p["age"] < 18}
    if school_given: e["is_in_k12_school"] = {str(year): 5 <= p["age"] < 18 and p.get("k12", True)}
    if p["cofa"]: e["immigration_status"] = {str(year): "COFA_RESIDENT"}; e["years_since_us_entry"] = {str(year): 1}
    return e


def block(f):
    """Homes that can share a simulation."""
    return f["year"], bool(f.get("by_month")), any(p.get("dep") for p in f["people"]), any(p.get("k12") is False for p in f["people"]), tuple(f.get("unit") or ())


def situation(fams, year, by_month):
    roles, school_given = block(fams[0])[2:4]
    s = {k: {} for k in ("people", "tax_units", "marital_units", "families", "spm_units", "households")}
    for h, f in enumerate(fams):
        names = [f"p{h}_{i}" for i in range(len(f["people"]))]
        for i, p in enumerate(f["people"]): s["people"][names[i]] = entries(p, i + 1, year, by_month, roles, school_given)
        for key, sets in (("tax_units", f["taxes"]), ("marital_units", f["marital"])):
            for u, members in enumerate(sets): s[key][f"{key[0]}{h}_{u}"] = {"members": [names[i] for i in members]}
        s["families"][f"f{h}"] = {"members": names}
        s["spm_units"][f"s{h}"] = {"members": names, **{k: {str(year): v} for k, v in (f.get("unit") or {}).items()}}
        s["households"][f"h{h}"] = {"members": names, "state_code": {str(year): f.get("state", "AR")}}
    return s


if __name__ == "__main__":
    inp, out = sys.argv[3:5]; fams = json.load(open(inp)); amounts = np.zeros((3, len(fams), 12))
    blocks = {}
    for i, f in enumerate(fams): blocks.setdefault(block(f), []).append(i)
    for (year, by_month, *_), idx in blocks.items():
        for start in range(0, len(idx), 2500):
            part = idx[start:start + 2500]; sim = Simulation(situation=situation([fams[i] for i in part], year, by_month))
            for m in range(12):
                for v, var in enumerate(("ar_tea", "snap", "ar_tea_has_other_family")):
                    if var in sim.tax_benefit_system.variables: amounts[v, part, m] = np.asarray(sim.calculate(var, year if v == 2 else f"{year}-{m + 1:02d}")).astype(float)
            del sim
    np.savez(out, amounts=amounts)
