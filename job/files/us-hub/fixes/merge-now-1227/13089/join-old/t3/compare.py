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
        kind = int(rng.integers(3))  # 0 alone, 1 with one parent, 2 with two parents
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
        if year == 2027:
            for n in names: people[n]["medicaid_community_engagement_review"] = {"2027-07": str(rng.choice(["NONE", "APPLICATION", "RENEWAL"]))}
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
# The limits: the adult group's, the young adult group's, and the work test's income, one cent below, at and above.
YOUNG = {"MA": 1.55, "NY": 1.55, "DC": 2.21, "ME": 3.05}
def homes(year, rows):
    """rows: name, state, age, income, extra inputs of the young person. In New York the income is a parent's."""
    s = {k: {} for k in ("people", "households", "tax_units", "spm_units", "families", "marital_units")}
    for n, (name, st, age, inc, more) in enumerate(rows):
        kid = {"age": {year: age}, "person_id": {year: 2 * n + 1}, "takes_up_medicaid_if_eligible": {year: True}, "employment_income": {year: 0.0 if st == "NY" else inc}, "parent_1_id": {year: 2 * n + 2 if st == "NY" else 0},
               "is_tax_unit_dependent": {year: st == "NY"}, "is_tax_unit_head": {year: st != "NY"}, "medicaid_community_engagement_review": {f"{year}-07": "NONE"}}
        for k, v in more.items(): kid[k] = v
        s["people"][name] = kid; who = [name]
        if st == "NY":
            s["people"][name + "_p"] = {"age": {year: 45}, "person_id": {year: 2 * n + 2}, "takes_up_medicaid_if_eligible": {year: True}, "employment_income": {year: inc}, "parent_1_id": {year: 0}, "is_tax_unit_dependent": {year: False}, "is_tax_unit_head": {year: True}, "medicaid_community_engagement_review": {f"{year}-07": "NONE"}}
            who.append(name + "_p")
        s["households"]["h" + name] = {"members": who, "state_code": {year: st}}
        for k in ("tax_units", "spm_units", "families"): s[k][k[0] + name] = {"members": list(who)}
        for w in who: s["marital_units"]["m" + w] = {"members": [w]}
    return Simulation(situation=s), [n for n in s["people"]]
for year in (2026, 2027, 2028):
    sim, order = homes(year, [(f"g{st}", st, 20, 20000.0, {}) for st in YOUNG])
    level = dict(zip(order, np.asarray(sim.calculate("medicaid_income_level", year))))
    rows = []
    for st, young in YOUNG.items():
        guide = 20000 / float(level[f"g{st}"])
        for what, rate in (("adult", 1.38), ("young", young)):
            top = float(np.ceil(np.round(guide * rate / 12, 2)) * 12)
            for age in (18, 19, 20, 21):
                for cent in (-0.01, 0.0, 0.01):
                    rows.append((f"{st} {what} limit {top:.0f} age {age} cent {cent:+.2f}", st, age, top + cent, {}))
        if st != "NY":
            for cent in (-0.01, 0.0, 0.01):
                rows.append((f"{st} work-test income 6960 age 20 cent {cent:+.2f}", st, 20, 6960 + cent, {} if year != 2027 else {"medicaid_community_engagement_review": {"2027-07": "APPLICATION"}}))
        if year == 2027:
            for month, review in ((6, "APPLICATION"), (7, "APPLICATION"), (6, "RENEWAL"), (7, "RENEWAL")):
                rows.append((f"{st} no work, {review} in month {month}, age 20", st, 20, 0.0, {"medicaid_community_engagement_review": {f"2027-{month:02d}": review}, "medicaid_work_requirement_eligible": {year: False}} if st != "NY" else {"medicaid_community_engagement_review": {f"2027-{month:02d}": review}}))
    entered = [r for r in rows if "medicaid_work_requirement_eligible" in r[4]]
    plain = [r for r in rows if "medicaid_work_requirement_eligible" not in r[4]]
    names, cats, elig, share = [], [], [], []
    for part in (plain, entered):   # an entered calculated variable gets a run of its own
        if not part: continue
        sim, order = homes(year, part)
        keep = [i for i, n in enumerate(order) if not n.endswith("_p")]
        names += [order[i] for i in keep]
        cats += list(np.asarray(sim.calculate("medicaid_category", year).decode_to_str()).astype(str)[keep])
        elig += list(np.asarray(sim.calculate("is_medicaid_eligible", year))[keep]); share += list(np.asarray(sim.calculate("medicaid_federal_share", year))[keep])
    res[f"{year}lname"] = np.array(names); res[f"{year}lcat"] = np.array(cats); res[f"{year}lelig"] = np.array(elig); res[f"{year}lshare"] = np.array(share)
    print(year, "limit homes", len(names), flush=True)
np.savez(out, **res)
