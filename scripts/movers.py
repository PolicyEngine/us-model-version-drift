"""Who gains and who loses SNAP in one state between two model commits. Totals and counts only; the saved arrays stay on the runner.
    movers.py save BUILD.h5 ARRAYS.npz FIPS YEAR          movers.py compare BEFORE.npz AFTER.npz OUT.json LABEL"""
import json, sys
import numpy as np
V = ["snap", "is_snap_eligible", "snap_gross_income", "snap_net_income", "snap_deductions", "snap_excess_shelter_expense_deduction", "snap_earned_income", "snap_unearned_income", "snap_assets"]
if sys.argv[1] == "save":
    import trial
    from importlib.metadata import version
    path, out, fips, year = sys.argv[2:6]; year = int(year)
    sim = trial.simulate(trial.state(trial.File(path), int(fips)), year); r = {}
    names = [n for n in V if n in sim.tax_benefit_system.variables]
    for n in names:
        s = sim.calculate(n, year); assert sim.tax_benefit_system.variables[n].entity.key == "spm_unit", n
        r[n] = np.asarray(s.values, float); r["w"] = np.asarray(s.weights, float)
    share = np.asarray(sim.calculate("snap_income_counted_share", f"{year}-12").values, float); disc = np.asarray(sim.calculate("is_snap_state_discretion_ineligible_alien", f"{year}-12").values, bool)
    m = sim.populations["spm_unit"]; ent = m.members_entity_id; r["n_group"] = np.bincount(ent, disc, minlength=len(r["w"])); r["n_part"] = np.bincount(ent, share < 1, minlength=len(r["w"]))
    inc = sum(np.asarray(sim.calculate(n, f"{year}-12").values, float) for n in ("snap_earned_income_person", "snap_unearned_income_person")); r["group_income"] = np.bincount(ent, disc * inc, minlength=len(r["w"]))
    np.savez(out, **r); print("saved", version("policyengine-us"), version("policyengine-core"), len(r["w"]), names)
else:
    a, b = (dict(np.load(p)) for p in sys.argv[2:4]); w = a["w"]; assert np.array_equal(w, b["w"]); d = b["snap"] - a["snap"]; out = {"label": sys.argv[5]}
    def row(k):
        x = {"records": int(k.sum()), "units": round(float(w[k].sum())), "change_usd": round(float((w * d)[k].sum()))}
        for n in V:
            if n in a and n != "snap" and k.any(): x["mean_change_" + n] = round(float((w * (b[n] - a[n]))[k].sum() / w[k].sum()), 2)
        if k.any(): x["mean_december_income_of_group"] = round(float((w * b["group_income"])[k].sum() / w[k].sum()), 2)
        return x
    up, down = d > 0.5, d < -0.5
    out.update(snap_before_usd=round(float((w * a["snap"]).sum())), snap_after_usd=round(float((w * b["snap"]).sum())), all=row(np.ones(len(w), bool)), gain=row(up), lose=row(down), gain_from_zero=row(up & (a["snap"] <= 0)), lose_all=row(down & (b["snap"] <= 0)),
               has_group_member=row(b["n_group"] > 0), has_group_member_and_snap=row((b["n_group"] > 0) & ((a["snap"] > 0) | (b["snap"] > 0))), has_group_member_no_income=row((b["n_group"] > 0) & (b["group_income"] <= 0)))
    json.dump(out, open(sys.argv[4], "w"), indent=1); print(json.dumps(out, indent=1))
