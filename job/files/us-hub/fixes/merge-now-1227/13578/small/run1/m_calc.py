"""m_calc.py <core folder> <tree> <out.json> <plain|pairs|blanks|single|law|limits|early> <here>: the model's Medicaid households and amounts for the made-up homes.
plain: homes that enter the same calculated variables share a run. pairs: the same with another household before each home. blanks: plain, with every default that the website fills in.
single: some homes alone in a run. law: the hand rule's households entered, for the dollars. limits: homes at a limit. early: 2005 to 2015, amounts entered by hand."""
import collections, json, sys
core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402
import m_homes as K  # noqa: E402
import m_law as L  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
P = K.person
ON_PERSON = ["medicaid_household_size", "medicaid_household_income", "medicaid", "chip"]


def situation(homes, more=None):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        y, tag, p, f = str(h["year"]), f"h{n}_", h["people"], h["f"]
        names = [f"{tag}p{i}" for i in range(len(p))]
        child = [sum(i in q["parents"] for q in p) for i in range(len(p))]
        for i, q in enumerate(p):
            e = {"age": q["age"], "tax_unit_role_input": q["role"], "employment_income": q["wages"], "taxable_interest_income": q["interest"], "is_full_time_student": q["student"]}
            if h["way"] == "ids":
                e["person_id"] = n * 10 + i + 1
                for slot, parent in enumerate(q["parents"], 1):
                    e[f"parent_{slot}_id"] = n * 10 + parent + 1
            count = child[i] if h["way"] == "counts" or h["way"] == "first only" and i == 0 else 0
            if count or mode == "blanks":
                e["own_children_in_household"] = count
            if mode == "blanks":
                e = {"parent_1_id": 0, "parent_2_id": 0, "is_separated": False, "current_pregnancies": 0, **e}
            if more:
                e.update(more(h, i))
            s["people"][names[i]] = {k: {y: v} for k, v in e.items()}
        whole = {"members": names}
        s["families"][tag], s["spm_units"][tag] = dict(whole), dict(whole)
        s["households"][tag] = {**whole, "state_code": {y: h["state"]}}
        for u in sorted({q["unit"] for q in p}):
            unit = {"members": [a for a, q in zip(names, p) if q["unit"] == u]}
            if f and f["entered"]:
                unit["tax_unit_is_filer"] = {y: f["files"][u]}
            if f and f["says"][u] or mode == "blanks":
                unit["medicaid_applicant_expects_to_file"] = {y: bool(f and f["says"][u])}
            s["tax_units"][f"{tag}t{u}"] = unit
        for i, q in enumerate(p):
            if q["spouse"] is None or q["spouse"] > i:
                s["marital_units"][f"{tag}m{i}"] = {"members": [names[i]] + ([] if q["spouse"] is None else [names[q["spouse"]]])}
    return s


def run(homes, take, extra=()):
    y = homes[0]["year"]
    more = None
    if mode == "law":
        rows = {id(h): L.law(h) for h in homes}
        def more(h, i):
            size, income = rows[id(h)][i] or (1, 0)
            return {"medicaid_household_size": size, "chip_household_size": size, "medicaid_household_income": income}
    s = situation(homes, more)
    order = [a for a in s["people"]]
    sim = Simulation(situation=s)
    v = {n: np.asarray(sim.calculate(n, y), dtype=float) for n in [*ON_PERSON, *extra]}
    ptc = np.asarray(sim.calculate("aca_ptc", y), dtype=float)
    where = {a: i for i, a in enumerate(order)}; units = {a: i for i, a in enumerate(s["tax_units"])}
    result = []
    for i in take:
        rows = [where[f"h{i}_p{j}"] for j in range(len(homes[i]["people"]))]
        result.append({**{n: [round(float(v[n][q]), 2) for q in rows] for n in v}, "aca_ptc": [round(float(ptc[units[f"h{i}_t{u}"]]), 2) for u in sorted({q["unit"] for q in homes[i]["people"]})]})
    return result


def neighbour(h, n):
    """Another kind of home, with the same entered calculated variables."""
    entered = bool(h["f"] and h["f"]["entered"])
    a = [P(46, 0, "HEAD", 5000 if entered else 0), P(20, 0, "DEPENDENT", 9305, parents=[0], spouse=2), P(20, 1, "DEPENDENT", 0, parents=[3], spouse=1), P(48, 1, "HEAD", 36000)]
    b = [P(41, 0, "HEAD", 40000), P(20, 0, "DEPENDENT", 3000, parents=[0, 3], spouse=2), P(22, 1, "DEPENDENT", 0, spouse=1), P(43, 1, "HEAD", 52000), P(9, 0, "DEPENDENT", parents=[0, 3])]
    p, files = ((a, [False, True]), (b, [True, True]))[n % 2]
    return dict(id=-1, year=h["year"], state="OH", way=("none", "ids", "counts")[n % 3], people=p, f=dict(files=files, entered=entered, says=[False, False]))


found, homes = {}, K.all_homes()
if mode in ("plain", "pairs", "blanks", "law"):
    groups = collections.defaultdict(list)
    for h in homes:
        if mode != "blanks" or h["way"] != "ids":
            groups[h["year"], bool(h["f"] and h["f"]["entered"])].append(h)
    for k in sorted(groups):
        batch, take = groups[k], range(len(groups[k]))
        if mode == "pairs":
            batch = [x for n, h in enumerate(groups[k]) for x in (neighbour(h, n), h)]; take = range(1, len(batch), 2)
        found.update((h["id"], v) for h, v in zip(groups[k], run(batch, take), strict=True))
        print(mode, k, len(groups[k]), flush=True)
elif mode == "single":
    for h in homes[::37]:
        found[h["id"]] = run([h], [0])[0]
elif mode == "limits":
    base = dict(files=[True, True], entered=False, says=[False, False])
    def home(name, x_interest, a_age, b_age, x_age=46, a=9305, y=2025, way="none"):
        p = [P(x_age, 0, "HEAD", 0, x_interest, parents=()), P(a_age, 0, "DEPENDENT", a, parents=[0], spouse=2), P(b_age, 1, "DEPENDENT", 0, parents=[3], spouse=1), P(48, 1, "HEAD", 36000)]
        return name, dict(id=name, year=y, state="OH", way=way, people=p, f=base)
    rows = [home(f"claimant's interest ${x}, 2025", x, 20, 20) for x in (15749.99, 15750, 15750.01, 23624.99, 23625, 23625.01)]
    rows += [home(f"claimant's interest ${x}, 2026", x, 20, 20, y=2026) for x in (16099.99, 16100, 16100.01, 24149.99, 24150, 24150.01)]
    rows += [home(f"spouse of {g}, claimant without income, {w}", 0, g, 20, way=w) for g in (18, 19, 20) for w in ("none", "counts", "ids")]
    rows += [home(f"claimant of {g}, spouse of 20, without income", 0, 20, 20, x_age=g) for g in (31, 32, 33)]
    for name, h in rows:
        r = run([h], [0], ["medicaid_claimed_by_parent_in_tax_unit", "medicaid_uses_non_filer_rules"])[0]
        sim = Simulation(situation=situation([h])); r["files"] = [bool(x) for x in sim.calculate("tax_unit_is_filer", h["year"])]
        found[name] = r
elif mode == "early":
    READ = ["medicaid_household_income_member", "medicaid_claimed_by_parent_in_tax_unit", "medicaid_tax_dependent_exception_other_than_spouse_or_child", "medicaid_tax_dependent_exception_living_with_both_parents", "medicaid_uses_non_filer_rules", "medicaid_household_size", "medicaid_household_income", "medicaid_household_pregnancies"]
    couple = lambda a, b: [P(46, 0, "HEAD"), P(a, 0, "DEPENDENT", parents=[0], spouse=2), P(b, 1, "DEPENDENT", parents=[3], spouse=1), P(48, 1, "HEAD")]
    SETS = {"one person of 32": [P(32, 0, "HEAD")], "parent and child of 10": [P(32, 0, "HEAD"), P(10, 0, "DEPENDENT", parents=[0])], "parent and child of 20": [P(46, 0, "HEAD"), P(20, 0, "DEPENDENT", parents=[0])], "spouses of 20 on two returns": couple(20, 20), "spouses of 18 on two returns": couple(18, 18)}
    MONEY = [30000, 2100, 1900, 36000]
    for year in range(2005, 2016):
        for state in ("OH", "AK"):
            for name, people in SETS.items():
                for way in ("none", "counts", "ids"):
                    for step in range(4):
                        if state == "AK" and (way != "none" or step != 2):
                            continue
                        def hand(h, i):
                            e = {"medicaid_magi_person": MONEY[i], "medicaid_person_is_required_to_file": people[i]["role"] != "DEPENDENT"}
                            if step >= 1:
                                e["medicaid_non_filer_child_age_eligible"] = people[i]["age"] < 19
                            if step >= 2:
                                e["is_qualifying_child_dependent"] = people[i]["role"] == "DEPENDENT" and people[i]["age"] < 19
                            if step >= 3:
                                e["medicaid_uses_non_filer_rules"] = False
                            return e
                        h = dict(year=year, state=state, way=way, people=people, f=None)
                        sim = Simulation(situation=situation([h], hand)); row = {}
                        for n in READ:
                            try:
                                row[n] = [round(float(x), 2) for x in sim.calculate(n, year)]
                            except Exception as error:  # a stop is a result here
                                row[n] = f"STOP {type(error).__name__}"
                        found[f"{year} {state} {name}, {way}, entered {step}"] = row
json.dump(found, open(out, "w"))
print(mode, len(found), "results", flush=True)
