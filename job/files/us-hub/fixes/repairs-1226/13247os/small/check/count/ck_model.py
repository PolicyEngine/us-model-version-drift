"""ck_model.py <tree> <homes.json> <answers.json>"""
import json, os, sys
import numpy as np
sys.path[:0] = [os.environ["COREPATH"], sys.argv[1]]
os.chdir(sys.argv[1])
from policyengine_us import Simulation

homes = json.load(open(sys.argv[2]))
Y, months = "2026", [f"2026-{m:02}" for m in range(1, 13)]
flat = lambda x: {m: x for m in months}
usd = lambda c: {Y: c / 100}
answers = {}
for named in (False, True):
    those = [h for h in homes if (h["group"] == "named") == named]
    s = {k: {} for k in ("people", "marital_units", "families", "tax_units", "spm_units", "households")}
    for h in those:
        key, names = f"h{h['id']}", []
        for i, p in enumerate(h["people"]):
            name = f"{key}_{i}"
            names.append(name)
            s["people"][name] = {"age": {Y: p["age"]}, "employment_income": usd(p.get("wages", 0)), "self_employment_income": usd(p.get("own", 0)), "alimony_income": usd(p.get("alimony", 0)),
                                 "child_support_expense": usd(p.get("support", 0)), "ssi": flat(0), "weekly_hours_worked_before_lsr": {Y: 0 if p.get("kid") else 40},
                                 "is_tax_unit_dependent": {Y: bool(p.get("kid"))}, "immigration_status": {Y: "UNDOCUMENTED" if p["bad"] else "CITIZEN"}}
            s["marital_units"]["m" + name] = {"members": [name]}
        s["spm_units"][key] = {"members": names, "housing_cost": usd(h["rent"]), "childcare_expenses": usd(h["care"]), "snap_utility_allowance": flat(h["allowance"]), "tanf": flat(0),
                               "snap_self_employment_income_expense": usd(sum(p.get("costs", 0) for p in h["people"]))}
        s["households"][key] = {"members": names, "state_code": {Y: h["state"]}}
        s["families"][key] = {"members": names}
        s["tax_units"][key] = {"members": names}
    sim = Simulation(situation=s)
    for m in ((6, 9, 10) if named else (6, 11)):
        at = f"2026-{m:02}"
        got = [np.asarray(sim.calculate(v, at)).astype(float) for v in ("snap", "snap_unit_size", "snap_earned_income", "snap_net_income")]
        for i, h in enumerate(those):
            if named or h["month"] == m:
                answers.setdefault(h["id"], []).append([round(float(g[i]), 4) for g in got])
json.dump(answers, open(sys.argv[3], "w"))
print(len(answers), "homes")
