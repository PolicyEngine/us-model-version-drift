"""13130: made-up homes with a tax unit of minors only. homes.py STATE computes one state of the code; homes.py compare compares MAIN and NOW.
The federal law below uses nothing of the package."""
import json, os, pickle, random, sys
from collections import Counter, defaultdict

OUT = "/w/homes-out"
YEARS = [2024, 2025, 2026]
W, SE, INT, SURV = "employment_income_before_lsr", "self_employment_income_before_lsr", "taxable_interest_income", "social_security_survivors"
STATES = dict(CA=39, TX=30, FL=23, NY=20, PA=13, IL=13, OH=12, GA=11, NC=11, MI=10, NJ=9, VA=9, WA=8, AZ=7, TN=7, MA=7, IN=7, MO=6, MD=6, WI=6, CO=6, MN=6, SC=5, AL=5, LA=5, KY=5, OR=4,
              OK=4, CT=4, UT=3, IA=3, NV=3, AR=3, MS=3, KS=3, NM=2, NE=2, ID=2, WV=2, HI=1, NH=1, ME=1, MT=1, RI=1, DE=1, SD=1, ND=1, AK=1, DC=1, VT=1, WY=1)
TYPES = dict(teen_with_parents=35, teen_alone=15, teen_mother_with_parents=12, teen_mother_alone=8, teen_away_claimed=5, child_with_relative=10, siblings_alone=5, married_minors=3, unmarried_minor_parents=4, roommates=3)

# ---- federal law: standard deduction (single, head of household, joint), dependent floor and add-on, brackets, EITC, child tax credit
SD = {2024: (14600, 21900, 29200), 2025: (15750, 23625, 31500), 2026: (16100, 24150, 32200)}
DEP = {2024: (1300, 450), 2025: (1350, 450), 2026: (1350, 450)}
TEN = {2024: (11600, 16550, 23200), 2025: (11925, 17000, 23850), 2026: (12400, 17700, 24800)}
TWELVE = {2024: (47150, 63100, 94300), 2025: (48475, 64850, 96950), 2026: (50400, 67450, 100800)}
EIC = {2024: {1: (.34, 4213, 22720, .1598), 2: (.40, 6960, 22720, .2106), 3: (.45, 7830, 22720, .2106)},
       2025: {1: (.34, 4328, 23350, .1598), 2: (.40, 7152, 23350, .2106), 3: (.45, 8046, 23350, .2106)},
       2026: {1: (.34, 4427, 23890, .1598), 2: (.40, 7316, 23890, .2106), 3: (.45, 8231, 23890, .2106)}}
CTC = {2024: 2000, 2025: 2200, 2026: 2200}


def law(year, u):
    """u: status 0 single, 1 head of household, 2 joint; wages, se, interest, ss; claimed; eic_kids, ctc_kids, other_deps."""
    s = u.get("status", 0)
    net = u.get("se", 0) * .9235
    half = net * .153 / 2 if net >= 400 else 0
    base = u.get("wages", 0) + u.get("se", 0) - half + u.get("interest", 0)
    ss, prov = u.get("ss", 0), base + u.get("ss", 0) / 2
    lo, hi = (32000, 44000) if s == 2 else (25000, 34000)
    taxable_ss = 0 if prov <= lo else min(.5 * ss, .5 * (prov - lo)) if prov <= hi else min(.85 * ss, .85 * (prov - hi) + min(.5 * ss, .5 * (hi - lo)))
    agi = base + taxable_ss
    earned = u.get("wages", 0) + u.get("se", 0) - half
    sd = SD[year][s]
    if u.get("claimed"):
        sd = min(sd, max(DEP[year][0], earned + DEP[year][1]))
    ti = max(0, agi - sd)
    qbi = max(0, u.get("se", 0) - half)
    if qbi:
        ded = min(.2 * qbi, .2 * ti)
        if year >= 2026 and qbi >= 1000:
            ded = max(ded, 400)
        ti = max(0, ti - ded)
    a, b = TEN[year][s], TWELVE[year][s]
    tax = .10 * min(ti, a) + .12 * max(0, min(ti, b) - a) + .22 * max(0, ti - b)
    k, eic = min(3, u.get("eic_kids", 0)), 0
    if k and not u.get("claimed") and not u.get("qc_elsewhere"):
        rate, top, start, out = EIC[year][k]
        start += {2024: 6920, 2025: 7110, 2026: 7270}[year] if s == 2 else 0
        eic = max(0, min(top, rate * earned) - out * max(0, max(agi, earned) - start))
    n = u.get("ctc_kids", 0)
    credit = n * CTC[year] + 500 * u.get("other_deps", 0)
    used = min(tax, credit)
    actc = min(credit - used if n else 0, 1700 * n, .15 * max(0, earned - 2500)) if n else 0
    return dict(agi=agi, eitc=eic, actc=actc, income_tax=tax - used - actc - eic)


def wages(r, top=30000, none=.12):
    return 0 if r.random() < none else r.randint(500, top)


def families(n, seed):
    """The true families, each with its readings: how somebody enters them."""
    r, out = random.Random(seed), []
    for i in range(n):
        t = r.choices(list(TYPES), TYPES.values())[0]
        st = r.choices(list(STATES), STATES.values())[0]
        f = dict(i=i, type=t, state=st, year=YEARS[i % 3])
        person = lambda age, w=0, **k: dict(age=age, wages=w, **k)
        teen = person(r.choice([15, 16, 17, 17]), 0, student=r.random() < .75)
        x = r.random()
        def adults():
            two, base = r.random() < .5, r.choice([32, 38, 45, 52])
            a = [person(base, wages(r, 60000, .2))] + ([person(base - 2, wages(r, 40000, .4))] if two else [])
            return a, two and r.random() < .55
        P, R = [], []   # people; readings: (name, tax units, marital units, entries by person, law units {unit number: law entries})
        if t == "teen_alone":
            teen["wages"] = wages(r, 38000, .1)
            if x < .1: teen.update(se=r.randint(800, 20000), wages=0)
            elif x < .2: teen.update(ss=r.randint(2000, 14000), wages=min(teen["wages"], 14000))
            elif x < .3: teen["interest"] = r.randint(50, 2000)
            P = [teen]
            R = [("files alone", [[0]], [[0]], {}, {0: {}})]
        elif t == "teen_away_claimed":
            teen["wages"] = wages(r, 22000, .05)
            P = [teen]
            u = {0: dict(claimed=True)}
            R = [("claimed entered", [[0]], [[0]], {0: {"claimed_as_dependent_on_another_return": True}}, u), ("claimed left out", [[0]], [[0]], {}, u)]
        elif t in ("teen_with_parents", "child_with_relative"):
            a, married = adults()
            if t == "teen_with_parents":
                teen["wages"] = wages(r, 16000, .05)
                if x < .15: teen["interest"] = r.randint(50, 1300)
                minors = [teen] + ([person(r.randint(1, 14))] if r.random() < .4 else [])
            else:
                a = [dict(p, age=p["age"] + 15) for p in a]
                minors = [person(r.randint(0, 17), student=True)] + ([person(r.randint(0, 14))] if r.random() < .3 else [])
                if minors[0]["age"] < 15: minors[0]["student"] = False
                if x < .2: minors[0]["ss"] = r.randint(2000, 12000)
            P = a + minors
            k = len(a)
            au = [[0, 1]] if married else [[j] for j in range(k)]
            mu = au + [[j] for j in range(k, len(P))]
            m, rest = k, list(range(k + 1, len(P)))
            relatives = t == "child_with_relative"
            for flag in ("entered", "left out"):
                if relatives and rest:   # the children stand in a tax unit of their own
                    units, lu = au + [[m, *rest]], {len(au): dict(claimed=True)}
                else:
                    units, lu = [au[0] + rest, *au[1:], [m]], {len(au): dict(claimed=True)}
                e = {j: {"claimed_as_dependent_on_another_return": True} for j in units[-1]} if flag == "entered" else {}
                who = r.choice(["nobody", "one", "both"]) if not relatives else "nobody"
                for j in range(k):
                    if who == "both" or (who == "one" and j == 0): e.setdefault(j, {})["own_children_in_household"] = len(minors)
                ids = r.choice(["nobody", "one", "both"]) if not relatives else "nobody"
                if ids != "nobody":
                    for j in range(k, len(P)):
                        e.setdefault(j, {})["parent_1_id"] = ("id", 0)
                        if ids == "both" and k == 2: e[j]["parent_2_id"] = ("id", 1)
                R.append((f"own unit, claimed {flag}", units, mu, e, lu))
            full = {}
            if not relatives:
                for j in range(k): full[j] = {"own_children_in_household": len(minors)}
                for j in range(k, len(P)): full[j] = {"parent_1_id": ("id", 0), **({"parent_2_id": ("id", 1)} if k == 2 else {})}
            R.append(("in the adults' unit", [au[0] + list(range(k, len(P))), *au[1:]], mu, full, {}))
        elif t in ("teen_mother_alone", "teen_mother_with_parents"):
            mom = dict(teen, age=r.choice([15, 16, 17, 17, 17]), wages=wages(r, 34000 if t.endswith("alone") else 24000, .1))
            kids = [person(r.choice([0, 1, 2]))] + ([person(0)] if r.random() < .12 else [])
            if t == "teen_mother_alone":
                P = [mom, *kids]
                u = {0: dict(status=1, eic_kids=len(kids), ctc_kids=len(kids))}
                mu = [[j] for j in range(len(P))]
                R = [("one unit, child count left out", [list(range(len(P)))], mu, {}, u),
                     ("one unit, child count entered", [list(range(len(P)))], mu, {0: {"own_children_in_household": len(kids)}}, u)]
            else:
                a, married = adults()
                own = r.random() < .2   # she pays more than half of her own support
                f["pays_own_support"] = own
                P = a + [mom, *kids]
                k = len(a)
                au = [[0, 1]] if married else [[j] for j in range(k)]
                mu = au + [[j] for j in range(k, len(P))]
                hers = list(range(k, len(P)))
                if own:   # her parents' qualifying child without the support test (32(c)(3)(A)): no EITC; the home is her parents', so single
                    lu = {len(au): dict(ctc_kids=len(kids), qc_elsewhere=True)}
                    R = [("her own unit with the baby", au + [hers], mu, {k: {"own_children_in_household": len(kids)}}, lu)]
                else:
                    lu = {len(au): dict(claimed=True)}
                    R = [("own unit, claimed entered, baby with grandparent", [au[0] + hers[1:], *au[1:], [k]], mu, {k: {"claimed_as_dependent_on_another_return": True, "own_children_in_household": len(kids)}}, lu),
                         ("own unit with the baby, claimed entered", au + [hers], mu, {k: {"claimed_as_dependent_on_another_return": True, "own_children_in_household": len(kids)}}, lu),
                         ("own unit with the baby, claimed left out", au + [hers], mu, {k: {"own_children_in_household": len(kids)}}, lu)]
                    both = {"claimed_as_dependent_on_another_return": True, "lives_with_claiming_taxpayer": True, "own_children_in_household": len(kids)}
                    R.append(("own unit with the baby, claimed and living there entered", au + [hers], mu, {k: both}, lu))
                full = {j: {"own_children_in_household": 1} for j in range(k)}
                full[k] = {"own_children_in_household": len(kids), "parent_1_id": ("id", 0), **({"parent_2_id": ("id", 1)} if k == 2 else {})}
                for j in range(k + 1, len(P)): full[j] = {"parent_1_id": ("id", k)}
                R.append(("in the adults' unit", [au[0] + hers, *au[1:]], mu, full, {}))
        elif t == "siblings_alone":
            teen["wages"] = wages(r, 34000, .1)
            teen["age"] = r.choice([16, 17, 17])
            sib = [person(r.randint(5, teen["age"] - 1), student=False) for _ in range(r.choice([1, 1, 2]))]
            P = [teen, *sib]
            u = {0: dict(status=1, eic_kids=len(sib), ctc_kids=len(sib))}
            R = [("one unit", [list(range(len(P)))], [[j] for j in range(len(P))], {}, u)]
        elif t == "married_minors":
            P = [person(17, wages(r, 34000, .1)), person(r.choice([16, 17]), wages(r, 20000, .5))]
            baby = r.random() < .4
            if baby: P.append(person(0))
            kid = dict(eic_kids=int(baby), ctc_kids=int(baby))
            mu = [[0, 1]] + ([[2]] if baby else [])
            R = [("one joint unit", [list(range(len(P)))], mu, {}, {0: dict(status=2, **kid)})]
            if not baby: R.append(("two separate units", [[0], [1]], mu, {}, {0: {}, 1: {}}))
        elif t == "unmarried_minor_parents":
            P = [person(17, wages(r, 30000, .1)), person(r.choice([16, 17]), wages(r, 24000, .3)), person(r.choice([0, 1]))]
            mu = [[0], [1], [2]]
            lu = {0: dict(status=1, eic_kids=1, ctc_kids=1), 1: {}}
            for who in ("nobody", "one", "both"):
                e = {j: {"own_children_in_household": 1} for j in range({"nobody": 0, "one": 1, "both": 2}[who])}
                R.append((f"two units, child counted for {who}", [[0, 2], [1]], mu, e, lu))
        else:   # roommates of 15 to 17, both without parents
            P = [person(17, wages(r, 34000, .1)), person(r.choice([15, 16]), wages(r, 20000, .2))]
            R = [("two units", [[0], [1]], [[0], [1]], {}, {0: {}, 1: {}}), ("one unit, nothing entered", [[0, 1]], [[0], [1]], {}, {0: "both"})]
        x = random.Random(seed * 7919 + i)
        for p in P:
            if p["wages"]: p["hours"] = 38 if p["wages"] > 15000 else 20
        if x.random() < .4:
            for p in P:
                if p["age"] <= 5: p.update(care=x.randint(2400, 9600), care_hours=30, care_days=5)
        if t in ("teen_alone", "teen_mother_alone", "siblings_alone", "married_minors", "unmarried_minor_parents", "roommates") and x.random() < .5:
            P[0]["rent"] = x.randint(4800, 12000)
        f.update(people=P, readings=R)
        out.append(f)
    return out


def sweep():
    """The same six homes in every state, 2026."""
    out, n = [], 200000
    A = {"claimed_as_dependent_on_another_return": True}
    lone = lambda age, w=0, **k: dict(age=age, wages=w, **({"hours": 20} if w else {}), **k)
    baby = lambda: dict(age=1, wages=0, care=4800, care_hours=30, care_days=5)
    for st in STATES:
        kinds = [
            ("K1 parents without income, their 16-year-old files for wages of 4,000", "teen_with_parents", [lone(40), lone(38), lone(16, 4000, student=True), lone(8)],
             [("own unit, claimed entered", [[0, 1, 3], [2]], [[0, 1], [2], [3]], {0: {"own_children_in_household": 2}, 1: {"own_children_in_household": 2}, 2: {**A, "parent_1_id": ("id", 0), "parent_2_id": ("id", 1)}, 3: {"parent_1_id": ("id", 0), "parent_2_id": ("id", 1)}}, {1: dict(claimed=True)}),
              ("in the adults' unit", [[0, 1, 2, 3]], [[0, 1], [2], [3]], {0: {"own_children_in_household": 2}, 1: {"own_children_in_household": 2}, 2: {"parent_1_id": ("id", 0), "parent_2_id": ("id", 1)}, 3: {"parent_1_id": ("id", 0), "parent_2_id": ("id", 1)}}, {})]),
            ("K2 mother without income, her only child of 16 files for wages of 4,000", "teen_with_parents", [lone(40), lone(16, 4000, student=True)],
             [("own unit, claimed entered", [[0], [1]], [[0], [1]], {0: {"own_children_in_household": 1}, 1: {**A, "parent_1_id": ("id", 0)}}, {1: dict(claimed=True)}),
              ("in the adults' unit", [[0, 1]], [[0], [1]], {0: {"own_children_in_household": 1}, 1: {"parent_1_id": ("id", 0)}}, {})]),
            ("K3 grandmother of 60 with wages of 9,000, a child of 4 in care", "child_with_relative", [lone(60, 9000), dict(baby(), age=4)],
             [("own unit, claimed entered", [[0], [1]], [[0], [1]], {1: A}, {1: dict(claimed=True)}), ("in the adults' unit", [[0, 1]], [[0], [1]], {}, {})]),
            ("K4 mother of 17 alone with her baby, wages of 6,000, care", "teen_mother_alone", [lone(17, 6000), baby()],
             [("one unit, child count entered", [[0, 1]], [[0], [1]], {0: {"own_children_in_household": 1}}, {0: dict(status=1, eic_kids=1, ctc_kids=1)})]),
            ("K5 17-year-old alone without income", "teen_alone", [lone(17)], [("files alone", [[0]], [[0]], {}, {0: {}})]),
            ("K6 17-year-old with wages of 6,000 and a brother of 14", "siblings_alone", [lone(17, 6000), lone(14)], [("one unit", [[0, 1]], [[0], [1]], {}, {0: dict(status=1, eic_kids=1, ctc_kids=1)})]),
        ]
        for name, t, P, R in kinds:
            out.append(dict(i=n, type=t, sweep=name, state=st, year=2026, people=[dict(p) for p in P], readings=R)); n += 1
    return out


def controls(n, seed):
    """Homes in which every tax unit has an adult: nothing may move."""
    r, out = random.Random(seed), []
    fixed = [([(35, 24000)], []), ([(40, 30000), (38, 0)], []), ([(40, 30000), (38, 22000)], []), ([(32, 20000)], [4, 9]), ([(70, 0)], []), ([(70, 0), (60, 0)], []), ([(62, 9000)], []), ([(62, 9000)], [12]), ([(45, 40000), (44, 9000)], [16, 17])]
    for i in range(n):
        a, k = fixed[i] if i < len(fixed) else ([(r.randint(18, 80), wages(r, 60000, .3)) for _ in range(r.choice([1, 2]))], [r.randint(0, 17) for _ in range(r.choice([0, 1, 2]))])
        P = [dict(age=x, wages=w) for x, w in a] + [dict(age=x, wages=0) for x in k]
        if a[0][0] >= 62: P[0]["ss"] = 14000
        married = len(a) == 2 and r.random() < .6
        au = [[0, 1]] if married else [[j] for j in range(len(a))]
        units = [au[0] + list(range(len(a), len(P))), *au[1:]]
        if r.random() < .2 and not married and len(a) == 2 and i >= len(fixed): units = [list(range(len(P)))]
        out.append(dict(i=100000 + i, type="control", state=r.choices(list(STATES), STATES.values())[0], year=YEARS[i % 3], people=P, readings=[("adults", units, au + [[j] for j in range(len(a), len(P))], {}, {})]))
    return out


KEYS = {"wages": W, "se": SE, "interest": INT, "ss": SURV, "hours": "weekly_hours_worked_before_lsr", "care": "pre_subsidy_childcare_expenses", "care_hours": "childcare_hours_per_week", "care_days": "childcare_days_per_week", "rent": "pre_subsidy_rent"}


def situation(fams, year, twin=False, notanf=False):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    index, number = [], 1
    for f in fams:
        for q, (name, units, marital, entries, laws) in enumerate(f["readings"]):
            h = f"h{f['i']}r{q}"
            ids = [number + j for j in range(len(f["people"]))]
            number += len(ids)
            minor_only = {j for u in units if all(f["people"][j]["age"] < 18 for j in u) for j in u}
            first = {max(u, key=lambda j: f["people"][j]["age"]) for u in units if set(u) <= minor_only}
            if f["type"] == "married_minors": first |= {0, 1}
            for j, p in enumerate(f["people"]):
                e = {"age": {year: 18 if twin and j in first else p["age"]}, "person_id": {year: ids[j]}}
                for key, var in KEYS.items():
                    if p.get(key): e[var] = {year: p[key]}
                if "student" in p and p["age"] >= 15:
                    e["is_full_time_student"] = {year: bool(p["student"])}
                    e["is_in_secondary_school"] = {year: bool(p["student"])}
                for var, value in entries.get(j, {}).items():
                    e[var] = {year: ids[value[1]] if isinstance(value, tuple) else value}
                s["people"][f"{h}p{j}"] = e
            m = lambda js: {"members": [f"{h}p{j}" for j in js]}
            s["tax_units"].update({f"{h}t{x}": m(u) for x, u in enumerate(units)})
            s["marital_units"].update({f"{h}m{x}": m(u) for x, u in enumerate(marital)})
            everybody = m(range(len(f["people"])))
            s["families"][h + "f"] = dict(everybody)
            s["spm_units"][h + "s"] = dict(everybody, takes_up_tanf_if_eligible={year: False}) if notanf else dict(everybody)
            s["households"][h + "h"] = dict(everybody, state_code={year: f["state"]})
            index.append((f["i"], q, len(units)))
    return s, index


UNIT = ["adjusted_gross_income", "income_tax", "dependent_income_tax", "eitc", "refundable_ctc", "state_income_tax", "local_income_tax_before_refundable_credits", "premium_tax_credit_in_force"]
HOME = ["tanf", "snap", "child_care_subsidies", "wic", "free_school_meals", "reduced_price_school_meals", "household_benefits", "medicaid_cost", "chip", "is_medicaid_eligible", "is_chip_eligible", "household_net_income"]


def drawn():
    return families(1200, 13130) + controls(210, 31313) + sweep()


def compute(state):
    import numpy as np, time
    from policyengine_us import Simulation
    os.makedirs(OUT, exist_ok=True)
    for year in YEARS:
        t0 = time.time()
        mine = [f for f in drawn() if f["year"] == year]
        s, index = situation(mine, year, state == "TWIN", state == "NOTANF")
        sim, res = Simulation(situation=s), {"index": index}
        for v in UNIT:
            entity = sim.tax_benefit_system.variables[v].entity.key
            res["unit:" + v] = np.asarray(sim.calculate(v, year) if entity == "tax_unit" else sim.calculate(v, year, map_to="tax_unit"), dtype=float)
        for v in HOME: res["home:" + v] = np.asarray(sim.calculate(v, year, map_to="household"), dtype=float)
        if state in ("MAIN", "NOW"):   # each state's own pieces, for the returns whose state tax isn't the 18-year-old's
            res["head"] = np.asarray(sim.calculate("is_tax_unit_head", year, map_to="tax_unit"), dtype=float)
        pickle.dump(res, open(f"{OUT}/{state}-{year}.pkl", "wb"))
        print(state, year, len(mine), "families", len(index), "homes", sum(x[2] for x in index), "units", round(time.time() - t0), "s", flush=True)


def describe(f, reading):
    name, units, marital, entries, _ = reading
    P = ["/".join(f"{k}={v}" for k, v in p.items() if v or k == "age") for p in f["people"]]
    return f"{f['state']} {f['year']} {P} units {units} {entries}".replace("'", "").replace("claimed_as_dependent_on_another_return", "claimed").replace("own_children_in_household", "children").replace("(id, ", "(#")


CANT = {("teen_mother_with_parents", "own unit with the baby, claimed left out"): "her support isn't entered", ("teen_mother_with_parents", "her own unit with the baby"): "her support isn't entered",
        ("roommates", "one unit, nothing entered"): "their relation isn't entered"}
ADULTS = ("teen_with_parents", "child_with_relative", "teen_mother_with_parents")


def compare():
    fams = {f["i"]: f for f in drawn()}
    R = {(s, y): pickle.load(open(f"{OUT}/{s}-{y}.pkl", "rb")) for s in ("MAIN", "NOW", "TWIN", "NOTANF") for y in YEARS}
    count, most, why, homes, small = Counter(), defaultdict(float), Counter(), Counter(), Counter()
    rows, stater, meals, other, sweeps, fed, control = [], [], [], [], defaultdict(list), Counter(), 0
    by_income = Counter()
    for y in YEARS:
        r = {s: R[s, y] for s in ("MAIN", "NOW", "TWIN", "NOTANF")}
        place, u = {}, 0
        for h, (i, q, n) in enumerate(r["MAIN"]["index"]):
            place[i, q] = (h, u); u += n
        for h, (i, q, n) in enumerate(r["MAIN"]["index"]):
            f = fams[i]; reading = f["readings"][q]; key = (f["type"], reading[0]); u = place[i, q][1]
            U = lambda s, v, x: float(r[s]["unit:" + v][x])
            Z = lambda s, v, at=h: float(r[s]["home:" + v][at])
            if f["type"] == "control":
                control += any(abs(U("MAIN", v, u + x) - U("NOW", v, u + x)) > .005 for v in UNIT for x in range(n)) or any(abs(Z("MAIN", v) - Z("NOW", v)) > .005 for v in HOME)
                homes[key] += 1; continue
            if not reading[4]:   # the yardstick for the benefits; main and now have to be alike here too
                small["yardstick homes"] += 1
                small["yardstick homes that move"] += any(abs(Z("MAIN", v) - Z("NOW", v)) > .005 for v in HOME)
                continue
            total = lambda s, x: sum(U(s, v, x) for v in ("income_tax", "dependent_income_tax", "state_income_tax", "local_income_tax_before_refundable_credits"))
            gain, parts, moved = {"a": 0, "b": 0}, {}, False
            def add(name, main, now, a, b=None):
                nonlocal moved
                if abs(main - now) <= .01: return
                moved = True
                b = a if b is None else b
                parts[name] = (round(main, 2), round(now, 2), round(a, 2), round(b, 2))
                gain["a"] += abs(main - a) - abs(now - a); gain["b"] += abs(main - b) - abs(now - b)
            for x in range(n):
                l = reading[4].get(x)
                if l is None:
                    if abs(total("MAIN", u + x) - total("NOW", u + x)) > .01: small["an adult's return moves"] += 1; moved = True
                    continue
                people = [f["people"][j] for j in reading[1][x]]
                if l == "both":
                    L = [law(y, dict(wages=p["wages"])) for p in people]
                    L = {k: sum(z[k] for z in L) for k in L[0]}
                    at = [place[i, 0][1], place[i, 0][1] + 1]   # the same two on returns of their own
                else:
                    e = dict(l); filers = people[:2] if e.get("status") == 2 else people[:1]
                    for k in ("wages", "se", "interest", "ss"): e[k] = sum(p.get(k, 0) for p in filers)
                    if f["state"] == "AK": e["interest"] += {2024: 1702, 2025: 1000, 2026: 1000}[y] * len(filers) if PFD else 0
                    L = law(y, e)
                    at = [u + x]
                    if f["type"] == "teen_mother_with_parents" and not f.get("pays_own_support"): at = [place[i, 0][1] + x]
                sl = sum(U("TWIN", v, k) for k in at for v in ("state_income_tax", "local_income_tax_before_refundable_credits"))
                sm, sn = (sum(U(s, v, u + x) for v in ("state_income_tax", "local_income_tax_before_refundable_credits")) for s in ("MAIN", "NOW"))
                fm, fn = (U(s, "income_tax", u + x) + U(s, "dependent_income_tax", u + x) for s in ("MAIN", "NOW"))
                add("federal tax", fm, fn, L["income_tax"]); add("state tax", sm, sn, sl)
                on = lambda s: abs(U(s, "income_tax", u + x) - L["income_tax"]) <= 1 and abs(U(s, "adjusted_gross_income", u + x) - L["agi"]) <= 1
                fed[key, f"return's income and tax right: main {on('MAIN')}, now {on('NOW')}"] += 1
                if abs(sm - sn) > .01 and abs(sn - sl) > 1 and "sweep" not in f:
                    stater.append((f["state"], key, round(sm, 2), round(sn, 2), round(sl, 2), describe(f, reading)))
                ptc = 0 if (l != "both" and l.get("claimed")) else sum(U("TWIN", "premium_tax_credit_in_force", k) for k in at)
                add("premium tax credit", U("MAIN", "premium_tax_credit_in_force", u + x), U("NOW", "premium_tax_credit_in_force", u + x), ptc)
            std = place[i, len(f["readings"]) - 1][0] if f["type"] in ADULTS else None
            health = lambda s, at=h: Z(s, "medicaid_cost", at) + Z(s, "chip", at)
            aid = lambda s, at=h: sum(Z(s, v, at) for v in ("tanf", "snap", "child_care_subsidies"))
            if std is not None:
                add("health coverage", health("MAIN"), health("NOW"), health("MAIN", std))
                for name, v in (("cash aid", "tanf"), ("food aid", "snap"), ("child care", "child_care_subsidies")): add(name, Z("MAIN", v), Z("NOW", v), Z("MAIN", v, std))
            else:
                add("health coverage", health("MAIN"), health("NOW"), health("TWIN"))
                minor_children = f["type"] in ("teen_mother_alone", "unmarried_minor_parents", "siblings_alone") or (f["type"] == "married_minors" and len(f["people"]) == 3)
                ta, sa = (Z("TWIN", "tanf"), Z("TWIN", "snap")) if minor_children else (0, Z("NOTANF", "snap"))
                add("cash aid", Z("MAIN", "tanf"), Z("NOW", "tanf"), ta, 0)
                add("food aid", Z("MAIN", "snap"), Z("NOW", "snap"), sa, Z("NOTANF", "snap"))
                add("child care", Z("MAIN", "child_care_subsidies"), Z("NOW", "child_care_subsidies"), Z("TWIN", "child_care_subsidies"))
            mm, mn = (Z(s, "free_school_meals") + Z(s, "reduced_price_school_meals") for s in ("MAIN", "NOW"))
            if abs(mm - mn) > .01: meals.append((key, round(mm), round(mn), describe(f, reading)))
            rest = [Z(s, "household_benefits") - aid(s) - m - Z(s, "wic") for s, m in (("MAIN", mm), ("NOW", mn))]
            if abs(rest[0] - rest[1]) > .5: other.append((key, round(rest[0]), round(rest[1]), describe(f, reading)))
            if "sweep" in f:
                for name, p in parts.items(): sweeps[f["sweep"], name].append((f["state"], *p))
                if moved: sweeps[f["sweep"], "TOTAL nearer, further, neither, by the first reading"].append((f["state"], round(gain["a"])))
                continue
            homes[key] += 1
            if not moved: count[key, "doesn't move"] += 1; continue
            ga, gb = gain["a"], gain["b"]
            w = "nearer" if ga > 1 and gb > 1 else "further" if ga < -1 and gb < -1 else "same distance or rounding" if abs(ga) <= 1 and abs(gb) <= 1 else "cash aid: entries can't tell"
            if key in CANT: w = "CAN'T TELL, " + CANT[key] + ": " + w
            count[key, w] += 1
            size = min(abs(ga), abs(gb)) if w in ("nearer", "further") else max(abs(ga), abs(gb))
            most[key, w] = max(most[key, w], size)
            main_part = max(parts, key=lambda p: abs(abs(parts[p][0] - parts[p][2]) - abs(parts[p][1] - parts[p][2]))) if parts else "other"
            why[w, key, main_part] += 1
            rows.append((w, key, main_part, round(ga), round(gb), parts, describe(f, reading), i, q))
    print("CONTROLS: homes with adults only", homes[("control", "adults")], "that move", control, "|", dict(small))
    print("== homes by kind and reading")
    for k in sorted(homes): print(k, homes[k], {w[1]: (c, round(most[w])) for w, c in sorted(count.items()) if w[0] == k})
    print("== the minors' federal return")
    for k in sorted({k[0] for k in fed}): print(k, {w[1]: c for w, c in sorted(fed.items()) if w[0] == k})
    print("== TOTALS over the random homes")
    tot = Counter()
    for (k, w), c in count.items(): tot[w] += c
    print(dict(tot)); print({w: round(max(v for (k, x), v in most.items() if x == w)) for w in tot if w in {x for _, x in most}})
    print("== the largest part of the move")
    for (w, k, p), c in sorted(why.items(), key=lambda z: (z[0][0], -z[1])): print(w, "|", k, "|", p, c)
    print("== rows: the three largest of each kind, further ones first (part: main, now, law by reading a, by reading b)")
    shown, left = Counter(), 75
    order = {"further": 0, "cash aid: entries can't tell": 1, "nearer": 2}
    for row in sorted(rows, key=lambda z: (order.get(z[0], 3), -abs(z[3]))):
        g = (row[0], row[1], row[2]); shown[g] += 1
        if shown[g] <= (3 if row[0] == "further" else 1) and left: left -= 1; print(row)
    print("== state tax that isn't the 18-year-old's: state, kind, main, now, 18-year-old's", len(stater))
    seen = Counter()
    for z in sorted(stater, key=lambda z: (z[0], -abs(z[3] - z[4]))):
        seen[z[0], z[1][0]] += 1
        if seen[z[0], z[1][0]] <= 2: print(tuple(str(v)[:260] for v in z))
    print({str(k): v for k, v in seen.items()})
    print("== school meals", len(meals))
    for z in meals[:12]: print(z)
    print("== other benefits", len(other))
    for z in other[:12]: print(z)
    print("== the same homes in every state, 2026: state, main, now, law a, law b")
    for k in sorted(sweeps): print(k, len(sweeps[k]), " ".join("/".join(str(round(v)) if not isinstance(v, str) else v for v in z) for z in sweeps[k]))


PFD = True


def named():
    """Single homes: limits, entries, other years, blanks filled."""
    import numpy as np
    from policyengine_us import Simulation
    show = ["adjusted_gross_income", "income_tax", "eitc", "refundable_ctc", "state_income_tax"]
    def run(name, year, people, units=None, marital=None, state="TX", fill=False, extra=(), month=None, su=None):
        P = {f"p{j}": {k: ({year: v} if not isinstance(v, dict) else v) for k, v in p.items()} for j, p in enumerate(people)}
        g = lambda js: {"members": [f"p{j}" for j in js]}
        every = list(range(len(people)))
        s = {"people": P, "households": {"h": dict(g(every), state_code={year: state})}}
        if units: s["tax_units"] = {f"t{x}": g(u) for x, u in enumerate(units)}
        if marital: s["marital_units"] = {f"m{x}": g(u) for x, u in enumerate(marital)}
        if fill:
            s.update(families={"f": g(every)}, spm_units={"s": g(every)}, tax_units=s.get("tax_units", {"t0": g(every)}), marital_units=s.get("marital_units", {f"m{j}": g([j]) for j in every}))
            tbs = Simulation(situation=dict(people={"x": {"age": {year: 40}}})).tax_benefit_system
            plural, filled = {"person": "people", "tax_unit": "tax_units", "spm_unit": "spm_units", "marital_unit": "marital_units", "family": "families", "household": "households"}, 0
            for v in tbs.variables.values():
                if v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None): continue
                d = v.default_value
                d = d.name if hasattr(d, "name") else d
                if v.entity.key not in plural or not isinstance(d, (int, float, bool, str)): continue
                for member in s[plural[v.entity.key]].values():
                    if v.name not in member: member[v.name] = {year: d}; filled += 1
        try:
            sim = Simulation(situation=s)
            f = lambda v, t=year: [round(float(z), 2) for z in np.asarray(sim.calculate(v, t), dtype=float)]
            out = {v: f(v) for v in show}
            out["head/spouse/dep"] = ["".join(str(int(z)) for z in np.asarray(sim.calculate(v, year))) for v in ("is_tax_unit_head", "is_tax_unit_spouse", "is_tax_unit_dependent")]
            for v in extra: out[v] = f(v) if not month else [f(v, m) for m in month]
            print(f"HOME {name} | {year} |", " ".join(f"{k}={v}" for k, v in out.items()), f"(blanks filled {filled})" if fill else "", flush=True)
        except Exception as e: print(f"HOME {name} | {year} | STOPS {e!r}"[:400], flush=True)
    w = lambda x: {W: x}
    for x in (15749.99, 15750, 15750.01, 16000): run(f"17 alone, wages {x}", 2025, [dict(age=17, **w(x))])
    run("18 alone, wages 16000", 2025, [dict(age=18, **w(16000))])
    for y in (2018, 2020, 2021, 2023, 2027, 2030, 2035):
        run("17 alone, wages 20000", y, [dict(age=17, **w(20000))])
        run("mother of 17 with a baby, wages 16000", y, [dict(age=17, **w(16000)), dict(age=1)])
    run("mother of 17 with a baby, wages 16000", 2025, [dict(age=17, **w(16000)), dict(age=1)], extra=["household_net_income"])
    run("mother of 17 with a baby, every blank filled", 2025, [dict(age=17, **w(16000)), dict(age=1)], fill=True, extra=["household_net_income"])
    run("17 alone, every blank filled", 2025, [dict(age=17, **w(16000))], fill=True, extra=["household_net_income"])
    run("mother of 17, the child entered as a dependent", 2025, [dict(age=17, is_tax_unit_dependent=False, **w(16000)), dict(age=1, is_tax_unit_dependent=True)])
    run("17 and 15, both entered as dependents", 2025, [dict(age=17, is_tax_unit_dependent=True, **w(16000)), dict(age=15, is_tax_unit_dependent=True)])
    run("17 entered as a dependent, 15 with wages not", 2025, [dict(age=17, is_tax_unit_dependent=True), dict(age=15, is_tax_unit_dependent=False, **w(16000))])
    run("17 without wages, 15 with wages 16000", 2025, [dict(age=17), dict(age=15, **w(16000))])
    run("twins of 17, the second with wages 16000", 2025, [dict(age=17), dict(age=17, **w(16000))])
    run("head entered for the younger", 2025, [dict(age=17), dict(age=15, is_tax_unit_head=True, **w(16000))])
    run("married 17 and 16, one marital unit", 2025, [dict(age=17, **w(16000)), dict(age=16)], [[0, 1]], [[0, 1]])
    run("married 17 and 16, marital units left out", 2025, [dict(age=17, **w(16000)), dict(age=16)], [[0, 1]])
    run("married 17 and 16, roles entered", 2025, [dict(age=17, tax_unit_role_input="HEAD", **w(16000)), dict(age=16, tax_unit_role_input="SPOUSE")], [[0, 1]], [[0, 1]])
    run("married 18 and 17, one marital unit", 2025, [dict(age=18, **w(16000)), dict(age=17)], [[0, 1]], [[0, 1]])
    run("married 17 and 16, spouse entered", 2025, [dict(age=17, is_tax_unit_spouse=False, **w(16000)), dict(age=16, is_tax_unit_spouse=True)], [[0, 1]], [[0, 1]])
    run("unrelated 17 and 15 in one unit, relation entered as false", 2025, [dict(age=17, **w(16000)), dict(age=15, is_related_to_head_or_spouse=False)], [[0, 1]], [[0], [1]])
    three = [dict(age=40, **w(30000)), dict(age=17, **w(16000)), dict(age=1)]
    c = dict(claimed_as_dependent_on_another_return=True)
    run("mother of 17 with own unit at her mother's, nothing entered", 2025, three, [[0], [1, 2]], [[0], [1], [2]])
    run("the same, claimed entered", 2025, [three[0], dict(three[1], **c), three[2]], [[0], [1, 2]], [[0], [1], [2]])
    run("the same, claimed and living there entered", 2025, [three[0], dict(three[1], lives_with_claiming_taxpayer=True, **c), three[2]], [[0], [1, 2]], [[0], [1], [2]])
    run("the same, another taxpayer's qualifying child entered", 2025, [dict(three[0], is_qualifying_child_of_another_taxpayer=False), dict(three[1], is_qualifying_child_of_another_taxpayer=True), dict(three[2], is_qualifying_child_of_another_taxpayer=False)], [[0], [1, 2]], [[0], [1], [2]])
    run("mother of 18 with own unit at her mother's, nothing entered", 2025, [three[0], dict(three[1], age=18), three[2]], [[0], [1, 2]], [[0], [1], [2]])
    run("17 alone entered as not a child", 2025, [dict(age=17, is_child=False, **w(16000))])
    nd = dict(state="ND", month=["2026-01", "2026-09"], extra=["nd_tanf_standard_of_need", "nd_tanf"])
    run("ND 16 and 14", 2026, [dict(age=16), dict(age=14)], **nd)
    run("ND 15 and 12", 2026, [dict(age=15), dict(age=12)], **nd)
    run("ND 15 alone", 2026, [dict(age=15)], **nd)
    run("ND mother of 17 and baby", 2026, [dict(age=17, own_children_in_household=1), dict(age=1)], **nd)
    ok = {f"2026-{m:02}": True for m in range(1, 13)}; no = {f"2026-{m:02}": False for m in range(1, 13)}
    run("ND mother of 17 and baby, may live apart", 2026, [dict(age=17, own_children_in_household=1, nd_tanf_minor_caretaker_may_live_apart=ok), dict(age=1, nd_tanf_minor_caretaker_may_live_apart=no)], **nd)
    run("ND mother of 17 and baby, may not live apart", 2026, [dict(age=17, own_children_in_household=1, nd_tanf_minor_caretaker_may_live_apart=no), dict(age=1, nd_tanf_minor_caretaker_may_live_apart=no)], **nd)
    run("ND mother of 18 and baby", 2026, [dict(age=18, own_children_in_household=1), dict(age=1)], **nd)


if __name__ == "__main__" and len(sys.argv) > 1:
    if sys.argv[1] == "compare": compare()
    elif sys.argv[1].startswith("NAMED"): named()
    else: compute(sys.argv[1])
