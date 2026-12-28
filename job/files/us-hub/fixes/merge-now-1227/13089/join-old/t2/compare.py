"""One set of drawn homes at one tree; writes the results. argv: tree, core, out."""
import sys, os
tree, core, out = sys.argv[1:4]
sys.path[:0] = [core, tree]; os.chdir(tree)
import numpy as np
from policyengine_us import Simulation
rng = np.random.default_rng(13089)
N = 2500
ST = ["NY"] * 6 + ["MA"] * 5 + ["ME"] * 4 + ["DC"] * 4 + ["CA", "PA", "TX", "FL", "NC", "WA", "NE", "IL", "CT", "OH"]
res = {}
for year in (2026, 2027, 2028):
    people, hh, tu, spm, fam, mu = {}, {}, {}, {}, {}, {}
    for i in range(N):
        st = ST[rng.integers(len(ST))]
        kind = rng.integers(3)  # 0 alone, 1 with one parent, 2 with two parents
        names = []
        inc = float(rng.choice([0, 0, rng.integers(1, 46) * 1000 + rng.integers(100)]))
        def person(name, age, income, **kw):
            people[name] = {"age": {year: int(age)}, "employment_income": {year: float(income)}, "person_id": {year: len(people) + 1},
                "is_pregnant": {year: bool(kw.get("preg", False))}, "is_disabled": {year: bool(kw.get("dis", False))},
                "is_full_time_student": {year: bool(kw.get("stud", False))}, "immigration_status": {year: kw.get("imm", "CITIZEN")},
                "takes_up_medicaid_if_eligible": {year: True}, "is_tax_unit_dependent": {year: kw.get("dep", False)},
                "is_tax_unit_head": {year: kw.get("head", False)}, "is_tax_unit_spouse": {year: kw.get("spouse", False)},
                "parent_1_id": {year: kw.get("p1", 0)}, "parent_2_id": {year: kw.get("p2", 0)}}
            names.append(name); return len(people)
        ids = []
        for k in range(kind):
            ids.append(person(f"p{i}_{k}", rng.integers(38, 70), float(rng.choice([0, rng.integers(5, 60) * 1000])), head=k == 0, spouse=k == 1))
        kid_age = int(rng.choice([18, 19, 19, 19, 20, 20, 20, 21]))
        person(f"k{i}", kid_age, inc if kind == 0 else float(rng.choice([0, 0, rng.integers(1, 20) * 1000])), preg=rng.random() < 0.05, dis=rng.random() < 0.08,
               stud=rng.random() < 0.4, imm=str(rng.choice(["CITIZEN"] * 8 + ["LEGAL_PERMANENT_RESIDENT", "DACA", "UNDOCUMENTED"])),
               dep=kind > 0, head=kind == 0, p1=ids[0] if ids else 0, p2=ids[1] if len(ids) > 1 else 0)
        hh[f"h{i}"] = {"members": list(names), "state_code": {year: st}}
        for d, c in ((tu, "t"), (spm, "s"), (fam, "f")): d[f"{c}{i}"] = {"members": list(names)}
        if kind == 2: mu[f"m{i}a"] = {"members": names[:2]}; mu[f"m{i}b"] = {"members": names[2:]}
        else:
            for j, n in enumerate(names): mu[f"m{i}_{j}"] = {"members": [n]}
    sim = Simulation(situation={"people": people, "households": hh, "tax_units": tu, "spm_units": spm, "families": fam, "marital_units": mu})
    get = lambda v, p=year, **k: np.asarray(sim.calculate(v, p, **k))
    cat = sim.calculate("medicaid_category", year); res[f"{year}cat"] = np.asarray(cat.decode_to_str()).astype(str)
    for v in ("is_medicaid_eligible", "medicaid_enrolled", "medicaid", "medicaid_federal_share", "is_medicaid_ineligible_due_to_work_requirement", "chip", "is_aca_ptc_eligible", "is_medicaid_work_requirement_in_effect", "medicaid_work_requirement_eligible", "age"):
        res[f"{year}{v}"] = get(v)
    res[f"{year}snap"] = get("snap", f"{year}-01"); res[f"{year}net"] = get("household_net_income")
    res[f"{year}state"] = np.asarray(sim.calculate("state_code_str", year, map_to="person") if False else np.array([hh["h" + n[1:].split("_")[0]]["state_code"][year] for n in people]))
    print(year, "people", len(people), flush=True)
np.savez(out, **res)
