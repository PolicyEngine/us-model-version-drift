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
            R.append(("in the adults' unit", [au[0] + list(range(k, len(P))), *au[1:]], mu, {}, {}))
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
                R.append(("in the adults' unit", [au[0] + hers, *au[1:]], mu, {k: {"own_children_in_household": len(kids)}}, {}))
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
        f.update(people=P, readings=R)
        out.append(f)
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


KEYS = {"wages": W, "se": SE, "interest": INT, "ss": SURV}


def situation(fams, year, twin=False):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    index, number = [], 1
    for f in fams:
        for q, (name, units, marital, entries, laws) in enumerate(f["readings"]):
            h = f"h{f['i']}r{q}"
            ids = [number + j for j in range(len(f["people"]))]
            number += len(ids)
            minor_only = {j for u in units if all(f["people"][j]["age"] < 18 for j in u) for j in u}
            first = {max(u, key=lambda j: f["people"][j]["age"]) for u in units if set(u) <= minor_only}
            for j, p in enumerate(f["people"]):
                e = {"age": {year: 18 if twin and j in first else p["age"]}, "person_id": {year: ids[j]}}
                for key, var in KEYS.items():
                    if p.get(key): e[var] = {year: p[key]}
                if "student" in p and p["age"] >= 15:
                    e["is_full_time_student"] = {year: bool(p["student"])}
                for var, value in entries.get(j, {}).items():
                    e[var] = {year: ids[value[1]] if isinstance(value, tuple) else value}
                s["people"][f"{h}p{j}"] = e
            m = lambda js: {"members": [f"{h}p{j}" for j in js]}
            s["tax_units"].update({f"{h}t{x}": m(u) for x, u in enumerate(units)})
            s["marital_units"].update({f"{h}m{x}": m(u) for x, u in enumerate(marital)})
            everybody = m(range(len(f["people"])))
            s["families"][h + "f"] = dict(everybody)
            s["spm_units"][h + "s"] = dict(everybody)
            s["households"][h + "h"] = dict(everybody, state_code={year: f["state"]})
            index.append((f["i"], q, len(units)))
    return s, index


TAX = ["adjusted_gross_income", "income_tax", "eitc", "refundable_ctc", "state_income_tax"]
FLAGS = ["is_medicaid_eligible", "is_chip_eligible", "is_aca_ptc_eligible", "is_ssi_eligible", "is_wic_eligible", "medicaid_household_size"]


def nodes(tbs, year):
    p = tbs.parameters(f"{year}-01-01")
    seen, order = set(), []
    def go(name, depth):
        if name in seen or name not in tbs.variables or depth > 6: return
        seen.add(name); order.append(name)
        adds = getattr(tbs.variables[name], "adds", None)
        if isinstance(adds, str):
            node = p
            try:
                for part in adds.split("."): node = getattr(node, part)
                adds = list(node)
            except Exception: adds = []
        for a in adds or []: go(a, depth + 1)
    for top in ["household_net_income", "household_net_income_including_health_benefits", "healthcare_benefit_value", "household_refundable_tax_credits", "household_tax_before_refundable_credits", *p.gov.household.household_benefits, *p.gov.household.household_state_benefits,
                *p.gov.household.household_health_benefits, "tanf", "child_care_subsidies", "medicaid", "chip", "aca_ptc", "wic", "snap"]:
        go(top, 0)
    return order


def compute(state):
    import numpy as np, time
    from policyengine_us import Simulation
    fams = families(1200, 13130) + controls(210, 31313)
    os.makedirs(OUT, exist_ok=True)
    twin = state == "TWIN"
    for year in YEARS:
        t0 = time.time()
        mine = [f for f in fams if f["year"] == year]
        s, index = situation(mine, year, twin)
        sim = Simulation(situation=s)
        res, bad = {"index": index}, []
        for v in TAX: res["unit:" + v] = np.asarray(sim.calculate(v, year), dtype=float)
        res["filing"] = [str(x) for x in sim.calculate("filing_status", year).decode_to_str()] if hasattr(sim.calculate("filing_status", year), "decode_to_str") else []
        if not twin:
            for v in nodes(sim.tax_benefit_system, year) + FLAGS:
                try: res["home:" + v] = np.asarray(sim.calculate(v, year, map_to="household"), dtype=float)
                except Exception as e: bad.append((v, repr(e)[:150]))
        res["bad"] = bad
        pickle.dump(res, open(f"{OUT}/{state}-{year}.pkl", "wb"))
        print(state, year, len(mine), "families", len(index), "homes", sum(x[2] for x in index), "units", "variables", len(res), "not calculated", bad[:8], round(time.time() - t0), "s", flush=True)


def describe(f, reading):
    name, units, marital, entries, _ = reading
    return f"{f['state']} {f['year']} {[tuple(p.items()) for p in f['people']]} units {units} marital {marital} entries {entries}".replace("'", "")


def compare():
    fams = {f["i"]: f for f in families(1200, 13130) + controls(210, 31313)}
    R = {(s, y): pickle.load(open(f"{OUT}/{s}-{y}.pkl", "rb")) for s in ("MAIN", "NOW", "TWIN") for y in YEARS}
    fed, state, moved, examples, homes, net = Counter(), Counter(), defaultdict(list), {}, Counter(), Counter()
    amounts, lawcheck = defaultdict(float), []
    control_moves = 0
    for y in YEARS:
        a, b, c = (R[s, y] for s in ("MAIN", "NOW", "TWIN"))
        u = 0
        for h, (i, q, n) in enumerate(a["index"]):
            f = fams[i]; reading = f["readings"][q]; key = (f["type"], reading[0])
            homes[key] += 1
            any_move = False
            for x in range(n):
                va, vb, vc = ({v: r["unit:" + v][u + x] for v in TAX} for r in (a, b, c))
                if f["type"] == "control":
                    control_moves += any(abs(va[v] - vb[v]) > .01 for v in TAX); continue
                l = reading[4].get(x)
                for v in TAX:
                    if l is None and abs(va[v] - vb[v]) > .01: fed[key, "ADULT UNIT MOVED " + v] += 1
                if l is None: continue
                people = [f["people"][j] for j in reading[1][x]]
                if l == "both":
                    L = [law(y, dict(wages=p["wages"])) for p in people]
                    L = {k: sum(z[k] for z in L) for k in L[0]}
                else:
                    e = dict(l)
                    filers = people[:2] if e.get("status") == 2 else people[:1]
                    for k in ("wages", "se", "interest", "ss"): e[k] = sum(p.get(k, 0) for p in filers)
                    L = law(y, e)
                da, db = abs(va["income_tax"] - L["income_tax"]), abs(vb["income_tax"] - L["income_tax"])
                w = "same" if abs(va["income_tax"] - vb["income_tax"]) <= .01 else "nearer" if db < da - 1 else "further" if db > da + 1 else "same distance"
                fed[key, w] += 1
                if abs(va["income_tax"] - vb["income_tax"]) > .01: any_move = True
                amounts[key, w] = max(amounts[key, w], abs(da - db))
                fed[key, "AGI " + ("right" if abs(vb["adjusted_gross_income"] - L["agi"]) <= 1 else "WRONG") + (" main right" if abs(va["adjusted_gross_income"] - L["agi"]) <= 1 else " main wrong")] += 1
                if db > 1: lawcheck.append((round(db, 2), key, w, {k: round(float(z), 2) for k, z in va.items()}, {k: round(float(z), 2) for k, z in vb.items()}, {k: round(float(z), 2) for k, z in L.items()}, a["filing"][u + x] if a["filing"] else "", b["filing"][u + x] if b["filing"] else "", describe(f, reading)))
                # state income tax against the same return with a filer of 18, whom main already treats as the head
                sa, sb, sc = (z["state_income_tax"] for z in (va, vb, vc))
                g = "same" if abs(sa - sb) <= .01 else "equals the 18-year-old's" if abs(sb - sc) <= .01 else "differs from the 18-year-old's"
                state[key, g] += 1
                if g.startswith("differs"): moved["STATE TAX " + f["state"]].append((sb - sa, round(float(sa), 2), round(float(sb), 2), round(float(sc), 2), key, describe(f, reading)))
                if g != "same": any_move = True
            u += n
            for v in a:
                if not v.startswith("home:") or v not in b: continue
                d = float(b[v][h] - a[v][h])
                if abs(d) > .5 or (v[5:] in FLAGS and d):
                    moved[v[5:]].append((d, float(a[v][h]), float(b[v][h]), key, describe(f, reading)))
                    if f["type"] == "control": control_moves += 1
                    any_move = True
            if any_move: net[key] += 1
    print("not calculated on MAIN", {y: R["MAIN", y]["bad"] for y in YEARS}, "\non NOW", {y: R["NOW", y]["bad"] for y in YEARS})
    print("CONTROLS: homes", sum(v for k, v in homes.items() if k[0] == "control"), "moves", control_moves)
    print("== homes run and homes with any move")
    for k in sorted(homes): print(k, homes[k], net[k])
    print("== federal income tax of the minors' units against the law")
    for k in sorted({k[0] for k in fed}): print(k, {w[1]: (c, round(amounts[k, w[1]])) if (k, w[1]) in amounts else c for w, c in sorted(fed.items()) if w[0] == k})
    print("== state income tax of the minors' units")
    for k in sorted({k[0] for k in state}): print(k, {w[1]: c for w, c in sorted(state.items()) if w[0] == k})
    print("== everything that moves, by variable")
    for v in sorted(moved, key=lambda v: -len(moved[v])):
        d = [m[0] for m in moved[v]]
        kinds = Counter(m[-2] for m in moved[v])
        print(f"{v}: up {sum(x > 0 for x in d)} max {max(d):.0f} | down {sum(x < 0 for x in d)} max {min(d):.0f} | {dict(kinds.most_common(6))}")
    print("== NOW differs from the federal law by more than $1, largest first per kind")
    shown = Counter()
    for row in sorted(lawcheck, key=lambda z: -z[0]):
        k = row[1], row[2]
        shown[k] += 1
        if shown[k] <= 2: print(row)
    print({str(k): v for k, v in shown.items()})
    skip = {"household_net_income", "household_net_income_including_health_benefits", "healthcare_benefit_value", "household_refundable_tax_credits", "household_tax_before_refundable_credits", "household_state_benefits"}
    print("== examples: largest move up and down for each benefit and flag")
    left = 150
    for v in sorted(moved, key=lambda v: -len(moved[v])):
        if v in skip or left <= 0 or any(w in v for w in ("payroll", "credits", "tax_before")): continue
        rows = sorted(moved[v], key=lambda m: m[0])
        for m in ([rows[0], rows[-1]] if len(rows) > 1 else rows):
            left -= 1
            print(v, [round(z, 2) if isinstance(z, float) else z for z in m])


if sys.argv[1] == "compare": compare()
else: compute(sys.argv[1])
