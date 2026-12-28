"""One version of the model: worker.py <tree> <core folder> <label> <out.json> <folder with homes.py>. Homes that enter the same calculated variables share a simulation, others never."""
import json, sys, time
sys.dont_write_bytecode = True
TREE, CORE, LABEL, OUT, HERE = sys.argv[1:6]
sys.path[:0] = [CORE, TREE, HERE]
import homes as H
import policyengine_us
assert policyengine_us.__file__.startswith(TREE), policyengine_us.__file__
LOTTERY = "ma_ccfa_lottery_lump_sum" in policyengine_us.CountryTaxBenefitSystem().variables
ROLE = {"H": "HEAD", "S": "SPOUSE", "D": "DEPENDENT"}
DAY = {2025: ("2025-01-13", "2025-01-06", "2024-12-04"), 2026: ("2026-01-12", "2026-01-05", "2025-12-03")}     # authorization, prize a week before, prize 40 days before


def situation(pairs, year, group):
    s = {k: {} for k in ("people", "tax_units", "families", "spm_units", "marital_units", "households")}; months = [f"{year}-{m:02}" for m in range(1, 13)]; day, inside, outside = DAY[year]
    for number, (name, home) in enumerate(pairs):
        ps = home["people"]; keys = [f"{name}_{i}" for i in range(1, len(ps) + 1)]
        for i, (key, p) in enumerate(zip(keys, ps), 1):
            row = {"age": p["age"], "tax_unit_role_input": ROLE[p["role"]], "employment_income_before_lsr": p["pay"], "weekly_hours_worked_before_lsr": p["hrs"], "is_full_time_student": bool(p["stu"] or 5 <= p["age"] < 18), "own_children_in_household": p["own"]}
            if p["days"]: row.update(childcare_attending_days_per_month=p["days"], childcare_hours_per_day=8)
            if group == "person_id":
                row["person_id"] = number * 100 + i
                for slot in ("p1", "p2"):
                    if p[slot]: row[f"parent_{slot[1]}_id"] = number * 100 + p[slot]
            if p["isp"] is not None: row["is_parent"] = p["isp"]
            s["people"][key] = {k: {str(year): v} for k, v in row.items()}
            if LOTTERY and p["win"]: s["people"][key]["ma_ccfa_lottery_lump_sum"] = {inside if p["when"] == "in" else outside: p["win"]}
            if LOTTERY and p["inst"]: s["people"][key]["ma_ccfa_lottery_monthly_installments"] = {m: p["inst"] for m in months}
            s["tax_units"].setdefault(f"{name}_{p['unit']}", {"members": []})["members"].append(key)
            s["marital_units"].setdefault(f"{name}_{p['mar'] or i}", {"members": []})["members"].append(key)
        s["families"][name] = {"members": keys}; s["households"][name] = {"members": keys, "state_code": {str(year): "MA"}}
        unit = {"members": keys, "spm_unit_pre_subsidy_childcare_expenses": {str(year): 12 * H.COST * sum(p["days"] > 0 for p in ps)}, "spm_unit_assets": {str(year): 0}, "ma_ccfa_enrolled": {m: not home["new"] for m in months}}
        if LOTTERY: unit["ma_ccfa_authorization_date"] = {m: day for m in months}
        s["spm_units"][name] = unit
    return s


def run(pairs, year, group):
    sim = policyengine_us.Simulation(situation=situation(pairs, year, group)); t = time.time()
    v = sum(sim.calculate("ma_ccfa", f"{year}-{m:02}").astype(float) for m in range(1, 13)); assert len(v) == len(pairs), (len(v), len(pairs)); w = sim.calculate("ma_ccfa_countable_income", f"{year}-06").astype(float); run.income.update({n: round(float(x), 2) for (n, _), x in zip(pairs, w)})
    run.took = time.time() - t; return {n: round(float(x), 2) for (n, _), x in zip(pairs, v)}


run.income = {}; ENTERS = H.make("a home that enters is_parent", [H.P(35, pay=36000, kids=[1], isp=True), H.K()], 2026); start = time.time(); result = {}
for year in (2025, 2026):
    homes = H.homes(year); groups = {}; got = {"together": {}, "beside": {}, "with is_parent": {}, "alone": {}}; run.income = {}
    for i, h in enumerate(homes): groups.setdefault(H.entered(h), []).append((f"h{i}", h))
    for group, pairs in groups.items():
        got["together"].update(run(pairs, year, group)); got.setdefault("income", {}).update({n: run.income[n] for n, _ in pairs}); took = run.took; k = max(1, len(pairs) // 3); mixed = []
        for j, pair in enumerate(pairs): mixed += [(f"n{pair[0]}", pairs[(j + k) % len(pairs)][1]), pair]
        got["beside"].update({n: v for n, v in run(mixed, year, group).items() if n[0] == "h"})
        if group != "is_parent": got["with is_parent"].update({n: v for n, v in run([("n", ENTERS), *pairs], year, group).items() if n[0] == "h"})
        for pair in pairs[:: max(1, len(pairs) // 12)][:12]: got["alone"].update(run([pair], year, group))
        print(LABEL, year, group, len(pairs), "homes, aid worked out in", f"{took:.2f} s, in all {time.time() - start:.0f} s", flush=True)
    result[year] = got
A = next(h for h in H.fixed(2026) if h["name"].startswith("A: one parent"))                 # a count for 2025 only, alone and beside a home with a count for 2026
for label, pairs in (("alone", [("a", A)]), ("beside a count for 2026", [("a", A), ("b", A)])):
    s = situation(pairs, 2026, "none")
    for key in [k for k in s["people"] if k.startswith("a_")]: s["people"][key]["own_children_in_household"] = {"2025": s["people"][key]["own_children_in_household"]["2026"]}
    sim = policyengine_us.Simulation(situation=s); print(LABEL, "one parent whose count is for 2025 only,", label, round(float(sum(sim.calculate("ma_ccfa", f"2026-{m:02}")[0] for m in range(1, 13))), 2), flush=True)
json.dump(result, open(OUT, "w")); print(LABEL, "done", f"{time.time() - start:.0f} s", flush=True)
