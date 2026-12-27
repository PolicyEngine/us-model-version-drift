"""model.py <tree> <or_draw_13283.json> <or_answers_13283.json>: the model's SNAP for each home, one simulation a year."""
import json, os, sys
import numpy as np
sys.path[:0] = [os.environ["COREPATH"], sys.argv[1]]
os.chdir(sys.argv[1])
from policyengine_us import Simulation

homes, answers = json.load(open(sys.argv[2])), {}
STATUS = ["UNDOCUMENTED", "DACA", "TPS"]
for year, listed in sorted({(h["year"], h["month"] == 0) for h in homes}):
    these = [h for h in homes if h["year"] == year and (h["month"] == 0) == listed]
    y, months = str(year), [f"{year}-{m:02}" for m in range(1, 13)]
    zero = {m: 0 for m in months}
    s = {"people": {}, "spm_units": {}, "households": {}, "tax_units": {}, "families": {}, "marital_units": {}}
    for h in these:
        names = []
        for i, p in enumerate(h["people"]):
            name = f"p{h['id']}_{i}"
            names.append(name)
            why = p.get("why")
            row = {"age": {y: p["age"]}, "employment_income": {y: p["wages"]}, "pension_income": {y: p["other"]}, "ssi": zero,
                   "weekly_hours_worked_before_lsr": {y: 0 if p.get("kid") or p.get("old") or why == "time limit" else 40},
                   "is_tax_unit_dependent": {y: bool(p.get("kid"))}, "snap_allowable_medical_expenses": {y: 0}}
            if why == "status":
                row["immigration_status"] = {y: STATUS[(h["id"] + i) % 3 if year >= 2022 else 0]}
            if why == "student":
                row["is_snap_ineligible_student"] = {m: True for m in months}
            s["people"][name] = row
            s["marital_units"]["m" + name] = {"members": [name]}
        key = f"h{h['id']}"
        s["spm_units"][key] = {"members": names, "housing_cost": {y: h["rent"]}, "childcare_expenses": {y: h["care"]}, "snap_utility_allowance": zero, "tanf": zero}
        s["households"][key] = {"members": names, "state_code": {y: h["state"]}}
        s["tax_units"][key] = {"members": names}
        s["families"][key] = {"members": names}
    simulation = Simulation(situation=s)
    if listed:
        by_month = [np.asarray(simulation.calculate("snap", m)) for m in months]
        for i, h in enumerate(these):
            answers[h["id"]] = [round(float(m[i]), 2) for m in by_month]
        continue
    for month in sorted({h["month"] for h in these}):
        when = f"{year}-{month:02}"
        got = {v: np.asarray(simulation.calculate(v, when)) for v in ("snap", "meets_tanf_non_cash_gross_income_test", "snap_unit_size")}
        for i, h in enumerate(these):
            if h["month"] == month:
                answers[h["id"]] = [round(float(got["snap"][i]), 2), bool(got["meets_tanf_non_cash_gross_income_test"][i]), int(got["snap_unit_size"][i])]
    print(year, len(these), "homes", flush=True)
json.dump(answers, open(sys.argv[3], "w"))
