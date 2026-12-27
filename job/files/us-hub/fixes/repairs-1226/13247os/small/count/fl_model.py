"""fl_model.py <tree> <fl_homes_13283.json> <fl_answers_13283.json>: the model's SNAP for each home in 2026."""
import json, os, sys
import numpy as np
sys.path[:0] = [os.environ["COREPATH"], sys.argv[1]]
os.chdir(sys.argv[1])
from policyengine_us import Simulation

homes, answers = json.load(open(sys.argv[2])), {}
STATUS = ["UNDOCUMENTED", "DACA", "TPS"]
y, months = "2026", [f"2026-{m:02}" for m in range(1, 13)]
zero = {m: 0 for m in months}
money = lambda cents: {y: cents / 100}
for listed in (False, True):
    these = [h for h in homes if (h["month"] == 0) == listed]
    s = {"people": {}, "spm_units": {}, "households": {}, "tax_units": {}, "families": {}, "marital_units": {}}
    for h in these:
        names = []
        for i, p in enumerate(h["people"]):
            name, why = f"p{h['id']}_{i}", p.get("why")
            names.append(name)
            hours = 10 if why == "sanction" else 0 if p.get("kid") or p.get("old") or why == "time limit" else 40
            row = {"age": {y: p["age"]}, "employment_income": money(p.get("wages", 0)), "pension_income": money(p.get("pension", 0)), "alimony_income": money(p.get("alimony", 0)),
                   "self_employment_income": money(p.get("business", 0) + (h["costs"] if p.get("business") else 0)), "social_security": money(p.get("social", 0)),
                   "child_support_expense": money(p.get("support", 0)), "snap_allowable_medical_expenses": money(p.get("medical", 0)),
                   "ssi": zero, "weekly_hours_worked_before_lsr": {y: hours}, "is_tax_unit_dependent": {y: bool(p.get("kid"))}}
            if why == "status":
                row["immigration_status"] = {y: "UNDOCUMENTED" if listed else STATUS[(h["id"] + i) % 3]}
            if why == "student":
                row["is_snap_ineligible_student"] = {m: True for m in months}
            if why == "sanction":
                row["is_snap_work_registration_noncompliant"] = {m: True for m in months}
            s["people"][name] = row
            s["marital_units"]["m" + name] = {"members": [name]}
        key = f"h{h['id']}"
        s["spm_units"][key] = {"members": names, "housing_cost": money(h["rent"]), "childcare_expenses": money(h["care"]), "snap_self_employment_income_expense": money(h["costs"]),
                               "snap_utility_allowance": {m: h["allowance"] for m in months}, "tanf": zero}
        s["households"][key] = {"members": names, "state_code": {y: h["state"]}}
        s["tax_units"][key] = {"members": names}
        s["families"][key] = {"members": names}
    simulation = Simulation(situation=s)
    if listed:
        got = [np.asarray(simulation.calculate("snap", m)) for m in months]
        for i, h in enumerate(these):
            answers[h["id"]] = [round(float(m[i]), 2) for m in got]
        continue
    for month in sorted({h["month"] for h in these}):
        got = {v: np.asarray(simulation.calculate(v, f"2026-{month:02}")) for v in ("snap", "snap_unit_size", "snap_earned_income", "snap_unearned_income", "snap_net_income")}
        for i, h in enumerate(these):
            if h["month"] == month:
                answers[h["id"]] = [round(float(got["snap"][i]), 2), int(got["snap_unit_size"][i]), *(round(float(got[v][i]), 4) for v in ("snap_earned_income", "snap_unearned_income", "snap_net_income"))]
print(len(answers), "homes", flush=True)
json.dump(answers, open(sys.argv[3], "w"))
