"""Made-up Florida homes for 2025 and 2026: draws them, works out what the model at one commit pays, and saves it.

homes.py <out.json>   Runs in the tree of one commit. The same seed gives the same homes at every commit.
Half of the homes are one SPM unit, a third are one household with several, and the rest are two families or a family and an unrelated adult."""
import json, random, sys

STD = {1: 180, 2: 241, 3: 303, 4: 364, 5: 426, 6: 487, 7: 549}


def person(age, *par, **k):
    return {**dict(age=age, par=list(par), ssi=0, hs=0, wages=0, support=0, benefit=0, undoc=0, rent=0, wed=0, mark=0, bank=0, unit=0, ret=0, role="", tax_child=0, noid=0), **k}


def wages(r, size):
    if r.random() < 0.45:
        return 0
    s = STD[min(max(size, 1), 7)]
    limits = [90, 200, s + 90, 2 * (s - 10) + 200]
    if r.random() < 0.5:
        return max(r.choice(limits) + r.choice([-1, 0, 1]), 0)
    return r.choice([50, 110, 250, 330, 420, 510, 620, 815, 1000, 1200])


def family(r, kind):
    """People of one family. The first one or two are the parents."""
    P = []
    kids = r.randint(1, 3)
    young = lambda lo=0, hi=15: r.randint(lo, hi)
    if kind in ("one", "grown", "student", "partner"):
        P.append(person(r.randint(34, 45), role="parent"))
        P += [person(young(), 0, role="child") for _ in range(kids)]
        if kind == "grown":
            P.append(person(r.randint(20, 25), 0, role="grown child"))
        if kind == "student":
            P.append(person(r.choice([18, 19]), 0, hs=1, role="student"))
        if kind == "partner":
            P.append(person(r.randint(34, 45), role="partner"))
    elif kind in ("two", "two grown"):
        wed = int(r.random() < 0.5)
        P += [person(r.randint(34, 45), role="parent", wed=wed) for _ in range(2)]
        P += [person(young(), 0, 1, role="child") for _ in range(kids)]
        if kind == "two grown":
            P.append(person(r.randint(20, 23), 0, 1, role="grown child"))
    elif kind == "grandmother":
        P.append(person(r.randint(52, 62), role="grandmother"))
        P.append(person(r.randint(20, 36), 0, role="parent"))
        P += [person(r.randint(0, max(P[1]["age"] - 18, 0)), 1, role="child") for _ in range(r.randint(1, 2))]
        if r.random() < 0.3:
            P.append(person(r.randint(6, 14), 0, role="grandmother's child"))
    elif kind == "teen":
        P.append(person(r.randint(36, 46), role="grandmother"))
        P.append(person(r.randint(16, 17), 0, hs=1, role="teen parent"))
        P.append(person(r.randint(0, 2), 1, role="child"))
        if r.random() < 0.3:
            P.append(person(r.randint(5, 12), 0, role="teen's brother"))
    elif kind == "wed17":
        P.append(person(17, wed=1, role="married, 17"))
        P.append(person(r.randint(18, 24), wed=1, role="spouse"))
        if r.random() < 0.5:
            P.append(person(r.randint(38, 48), role="her mother")); P[0]["par"] = [2]
        if r.random() < 0.3:
            P.append(person(0, 0, 1, role="child"))
    return P


def facts(r, P):
    """SSI, wages, support, benefits, citizenship and rent, each drawn by itself."""
    size = len(P)
    ssi_share = r.choice([0.0, 0.15, 0.35])
    for p in P:
        p["ssi"] = int(r.random() < ssi_share)
        adult = p["role"] in ("parent", "grown child", "partner", "grandmother", "spouse", "her mother")
        if adult or (p["hs"] and r.random() < 0.4):
            p["wages"] = wages(r, sum(1 for q in P if not q["ssi"]))
        if p["role"] in ("child", "student", "teen's brother", "grandmother's child") and r.random() < 0.18:
            p["support"] = r.choice([25, 61, 100, 190, 250, 310, 400])
        if p["role"] in ("parent", "grandmother") and r.random() < 0.06:
            p["benefit"] = r.choice([60, 200])  # disability benefits of their own
    for p in P:
        if p["role"] == "parent" and r.random() < 0.05:
            p["undoc"], p["ssi"] = 1, 0
    if r.random() < 0.9:
        P[0]["rent"] = r.choice([800, 800, 800, 32, 50, 51])
    return P


def split(r, P):
    """Puts one household into two or three SPM units, in the ways people were seen to be entered."""
    n = len(P)
    children = [i for i, p in enumerate(P) if p["age"] < 18]
    way = r.choice(["some children", "some children", "all children", "one other", "anybody"])
    if way == "some children":
        for i in r.sample(children, r.randint(1, len(children))):
            P[i]["unit"] = 1
    elif way == "all children":
        three = r.random() < 0.3
        for j, i in enumerate(children):
            P[i]["unit"] = 1 + (j if three else 0)
    elif way == "one other":
        P[r.randrange(1, n)]["unit"] = 1
    else:
        for p in P:
            p["unit"] = r.randrange(3)
    if len({p["unit"] for p in P}) < 2:
        P[r.choice(children)]["unit"] = 7
    return way


def draw(seed, number):
    r = random.Random(seed)
    kinds = ["one"] * 5 + ["two"] * 3 + ["grown"] * 2 + ["student", "partner", "two grown", "grandmother", "teen"]
    homes = []
    for k in range(number):
        part = "one unit" if k % 6 < 3 else "split" if k % 6 < 5 else "shared"
        kind = r.choice(kinds) if part != "one unit" or r.random() > 0.04 else "wed17"
        P = facts(r, family(r, kind))
        way = own = ""
        if part == "split":
            way = split(r, P)
            if r.random() < 0.1:  # the rent stands in another unit than the first person's
                i = r.choice([i for i, p in enumerate(P) if p["unit"] != P[0]["unit"]] or [0])
                P[0]["rent"], P[i]["rent"] = 0, P[0]["rent"]
        elif part == "shared":
            own = True
            n = len(P)
            if r.random() < 0.5:
                way = "unrelated adult"
                P.append(person(r.randint(25, 60), role="unrelated adult", wages=wages(r, 1), unit=5, ret=5))
            else:
                way = "two families"
                Q = facts(r, family(r, r.choice(["one", "two"])))
                for q in Q:
                    q["par"] = [n + i for i in q["par"]]; q["unit"] = q["ret"] = 5
                P += Q
        ids = r.random() < (0.35 if part == "one unit" else 0.65)
        entry = "ids" if ids else r.choice(["no ids", "no ids", "counts"])
        if ids and r.random() < 0.08:
            entry = "part of the ids"
            if r.random() < 0.5:  # one child without any id, or parent_1_id alone for everybody
                P[r.choice([i for i, p in enumerate(P) if p["par"] and p["age"] < 18] or [0])]["noid"] = 1
        one_return = r.random() < 0.6
        for i, p in enumerate(P):
            if not one_return and p["role"] in ("partner", "grown child", "grandmother") and i:
                p["ret"] = 10 + i
            p["mark"] = sum(1 for q in P if i in q["par"] and q["age"] < 18) if entry == "counts" else 0
        for year in (2025, 2026):
            homes.append(dict(id=f"{k}-{year}", part=part, kind=kind, way=way, entry=entry, own_rent=own, year=year, people=P))
    return homes


def named():
    """The kinds of the two reports, with ids (each child names its parent) and without."""
    A = lambda **k: k
    H = []

    def add(name, units, *P, **k):
        for i, u in enumerate(units):
            P[i]["unit"] = u
        for entry in ("ids", "no ids"):
            H.append(dict(id=f"{name}, {entry}", part="named", kind=name, way="", entry=entry, own_rent=k.get("own", False), year=2026, people=json.loads(json.dumps(P))))

    p = person
    add("R1 parent 36, child 8 | child 5 on SSI", [0, 0, 1], p(36, rent=800), p(8, 0), p(5, 0, ssi=1))
    add("R2 parent 36 and child 5, both on SSI | child 8 with the rent", [0, 0, 1], p(36, ssi=1), p(5, 0, ssi=1), p(8, 0, rent=800))
    add("R3 parent 36 on SSI, child 5 | child 8", [0, 0, 1], p(36, ssi=1, rent=800), p(5, 0), p(8, 0))
    add("R4 parent 36, child 5 on SSI | child 8", [0, 0, 1], p(36, rent=800), p(5, 0, ssi=1), p(8, 0))
    add("R5 parent 42, grown child 20, child 8 | child 5", [0, 0, 0, 1], p(42, rent=800), p(20, 0), p(8, 0), p(5, 0))
    add("R6 parent 42 on SSI, grown child 20, child 8 on SSI | child 5 on SSI", [0, 0, 0, 1], p(42, ssi=1, rent=800), p(20, 0), p(8, 0, ssi=1), p(5, 0, ssi=1))
    add("R7 parent 42 and child 8, both on SSI | grown child 20, child 5", [0, 0, 1, 1], p(42, ssi=1, rent=800), p(8, 0, ssi=1), p(20, 0), p(5, 0))
    add("R8 parent 42 | grown child 20, children 5 and 8 on SSI", [0, 1, 1, 1], p(42, rent=800), p(20, 0), p(5, 0, ssi=1), p(8, 0, ssi=1))
    add("R9 parent 34 on SSI w250, rent 32, child 5 | child 12 with 250 support", [0, 0, 1], p(34, ssi=1, wages=250, rent=32), p(5, 0), p(12, 0, support=250))
    for name, a, b, c in (("S1 38 on SSI, 16, 2", 1, 0, 0), ("S2 38, 16 on SSI, 2", 0, 1, 0), ("S3 38, 16, 2 on SSI", 0, 0, 1)):
        add(name + " | unrelated 46", [0, 0, 0, 5], p(38, ssi=a, rent=800), p(16, 0, ssi=b), p(2, 0, ssi=c), p(46, ret=5), own=True)
    add("S4 43, grown 18, 2 | unrelated 46", [0, 0, 0, 5], p(43, rent=800), p(18, 0, tax_child=1), p(2, 0), p(46, ret=5), own=True)
    add("S5 38 on SSI, 16, 9 | 31, 2", [0, 0, 0, 5, 5], p(38, ssi=1, rent=800), p(16, 0), p(9, 0), p(31, ret=5), p(2, 3, ret=5), own=True)
    add("S6 38, 16 on SSI, 9 | 31, 2", [0, 0, 0, 5, 5], p(38, rent=800), p(16, 0, ssi=1), p(9, 0), p(31, ret=5), p(2, 3, ret=5), own=True)
    add("G1 grandmother 40 on SSI, mother 17 | baby", [0, 0, 1], p(40, ssi=1, rent=800), p(17, 0, hs=1), p(1, 1))
    add("G2 grandmother 40 on SSI w250, mother 17, baby in one unit", [0, 0, 0], p(40, ssi=1, wages=250, rent=800), p(17, 0, hs=1, mark=1), p(1, 1))
    add("G3 grandmother 40 on SSI, mother 17, baby in one unit", [0, 0, 0], p(40, ssi=1, rent=800), p(17, 0, hs=1, mark=1), p(1, 1))
    add("G4 grandmother 40, mother 17 | baby", [0, 0, 1], p(40, rent=800), p(17, 0, hs=1), p(1, 1))
    add("G5 grandmother 40 w1000, mother 17 | baby", [0, 0, 1], p(40, rent=800, wages=1000), p(17, 0, hs=1), p(1, 1))
    add("G6 grandmother 40, mother 17, brother 8 | baby", [0, 0, 0, 1], p(40, rent=800), p(17, 0, hs=1), p(8, 0), p(1, 1))
    add("G7 grandmother 56, child 10, mother 30 | baby", [0, 0, 0, 1], p(56, rent=800), p(10, 0), p(30, 0), p(1, 2))
    add("G8 grandmother 56 w1000, mother 30 | child 10 of the grandmother, baby", [0, 0, 1, 1], p(56, rent=800, wages=1000), p(30, 0), p(10, 0), p(1, 1))
    add("G9 mother 30 | grandmother 56 w1000, baby", [0, 1, 1], p(30, 1), p(56, rent=800, wages=1000), p(1, 0))
    add("Y1 parents 22 and 18, student w290 | child 3 on SSI with the rent", [0, 0, 1], p(22), p(18, hs=1, wages=290), p(3, 0, 1, ssi=1, rent=800))
    add("Y2 parent 42, partner 43 w1000, child 8 | child 5", [0, 0, 0, 1], p(42, rent=800), p(43, wages=1000), p(8, 0), p(5, 0))
    add("Y3 parents 42 and 40, children 15 and 5, grown 20 and 21, support 194 and 314, one child apart", [0, 0, 0, 1, 0, 0], p(42, rent=800), p(40), p(15, 0, 1, support=194), p(5, 0, 1, support=314), p(20, 0, 1), p(21, 0, 1))
    add("Y4 parents 42 and 40 w395, grown 20 and 21 | child 7 on SSI", [0, 0, 0, 0, 1], p(42, rent=800, wages=395), p(40), p(20, 0, 1), p(21, 0, 1), p(7, 0, 1, ssi=1))
    add("Y5 parents 42 and 40, children 0, 8, 14, student 19 | child 14", [0, 0, 0, 0, 0, 0, 1], p(42, rent=800), p(40), p(0, 0, 1), p(8, 0, 1), p(14, 0, 1), p(19, 0, 1, hs=1), p(14, 0, 1))
    add("Y6 parent 42, children 16 and 6, partner 43 | child 3 on SSI", [0, 0, 0, 0, 1], p(42, rent=800), p(16, 0), p(6, 0), p(43), p(3, 0, ssi=1))
    add("Y7 parents in two units with a child each", [0, 0, 1, 1], p(36, rent=800), p(8, 0, 2), p(38), p(5, 0, 2))
    add("Y8 undocumented parent | child 8", [0, 1], p(36, rent=800, undoc=1), p(8, 0))
    add("Y9 undocumented parent, child 5 | child 8", [0, 0, 1], p(36, rent=800, undoc=1), p(5, 0), p(8, 0))
    add("B1 parent 42, grown child 20 with savings of 3,000, child 8 | child 5", [0, 0, 0, 1], p(42, rent=800), p(20, 0, bank=3000), p(8, 0), p(5, 0))
    add("B2 parent 36 with savings of 3,000 | child 8", [0, 1], p(36, rent=800, bank=3000), p(8, 0))
    add("B3 grandmother 56 with savings of 3,000, mother 30 | baby", [0, 0, 1], p(56, rent=800, bank=3000), p(30, 0), p(1, 1))
    add("T1 grandmother 37 | mother 17 w201 | baby with 250 support, brother 6", [0, 1, 2, 2], p(37, rent=800), p(17, 0, hs=1, wages=201), p(2, 1, support=250), p(6, 0))
    add("M1 married 17, spouse 20 on SSI w400", [0, 0], p(17, wed=1, rent=800), p(20, ssi=1, wages=400, wed=1))
    add("M2 the same with her mother 40", [0, 0, 0], p(17, 2, wed=1), p(20, ssi=1, wages=400, wed=1), p(40, rent=800))
    add("M3 married 17, spouse 20 without SSI", [0, 0], p(17, wed=1, rent=800), p(20, wed=1))
    add("M4 married 17, spouse 20 on SSI w400, baby", [0, 0, 0], p(17, wed=1, rent=800), p(20, ssi=1, wages=400, wed=1), p(0, 0, 1))
    for w in (269, 270, 330, 330.99, 331, 1000):
        add(f"W parent 36 on SSI w{w}, child 5 | child 8", [0, 0, 1], p(36, ssi=1, rent=800, wages=w), p(5, 0), p(8, 0))
    add("C1 children 10 and 8 without an adult, 8 on SSI with 300 support", [0, 0], p(10, rent=800), p(8, ssi=1, support=300))
    return H


def situation(homes, marital):
    people, groups = {}, {k: {} for k in ("households", "tax_units", "spm_units", "marital_units")}
    for h in homes:
        P, y, e = h["people"], str(h["year"]), h["entry"]
        months = [f"{y}-{m:02d}" for m in range(1, 13)]
        for i, p in enumerate(P):
            name = f"{h['id']}/{i}"
            d = {"age": {y: p["age"]}, "is_in_secondary_school": {y: bool(p["hs"])}, "is_full_time_student": {y: bool(p["hs"])}}
            if p["ssi"]: d["receives_ssi"] = {m: True for m in months}
            if p["wages"]: d["employment_income_before_lsr"] = {y: round(p["wages"] * 12, 2)}
            if p["support"]: d["child_support_received"] = {y: p["support"] * 12}
            if p["benefit"]: d["social_security_disability"] = {y: p["benefit"] * 12}
            if p["bank"]: d["bank_account_assets"] = {y: p["bank"]}
            if p["rent"]: d["pre_subsidy_rent"] = {y: p["rent"] * 12}
            if h["undoc"]: d["immigration_status"] = {y: "UNDOCUMENTED" if p["undoc"] else "CITIZEN"}
            if p["mark"]: d["own_children_in_household"] = {y: p["mark"]}
            if e in ("ids", "part of the ids"):
                d["person_id"] = {y: i + 1}
                for slot, q in enumerate([] if p["noid"] else p["par"] if e == "ids" or any(q["noid"] for q in P) else p["par"][:1]):
                    d[f"parent_{slot + 1}_id"] = {y: q + 1}
            if h["tax_child"]: d["is_child_of_tax_head"] = {y: bool(p["tax_child"] or (p["age"] < 18 and p["par"]))}
            people[name] = d
            for key, g in (("households", 0), ("tax_units", p["ret"]), ("spm_units", p["unit"]), ("marital_units", f"w{p['ret']}" if p["wed"] else i)):
                groups[key].setdefault(f"{h['id']}/{key[0]}{g}", {"members": []})["members"].append(name)
        groups["households"][f"{h['id']}/h0"]["state_code"] = {y: "FL"}
    if not marital:
        del groups["marital_units"]
    return {"people": people, **groups}


if __name__ == "__main__":
    from policyengine_us import Simulation

    homes = draw(13224, 2400) + named()
    for h in homes:
        h["undoc"] = any(p["undoc"] for p in h["people"])
        h["tax_child"] = any(p["tax_child"] for p in h["people"])
        h["marital"] = not (h["entry"] == "no ids" and h["id"].split("-")[0].isdigit() and int(h["id"].split("-")[0]) % 4 == 0)
        if any(p["wed"] for p in h["people"]):
            h["marital"] = True
    # One simulation for each set of entered variables that have a formula, and for each year.
    calculated = lambda h: (h["year"], h["marital"], h["undoc"], h["tax_child"], h["entry"] in ("ids", "part of the ids"), any(p["benefit"] for p in h["people"]))
    out = {}
    sets = sorted({calculated(h) for h in homes})
    for key in sets:
        some = [h for h in homes if calculated(h) == key]
        for start in range(0, len(some), 400):
            part = some[start:start + 400]
            sim = Simulation(situation=situation(part, key[1]))
            month = f"{key[0]}-04"
            pay, size = sim.calculate("fl_tca", month), sim.calculate("fl_tca_assistance_group_size", month)
            names = list(situation(part, key[1])["spm_units"])
            assert len(names) == len(pay)
            for name, a, n in zip(names, pay, size):
                row = out.setdefault(name.rsplit("/", 1)[0], [[], []])
                row[0].append(round(float(a), 2)); row[1].append(int(n))
    print(len(homes), "homes,", len(sets), "sets of calculated entries,", len(out), "with results", flush=True)
    json.dump({"homes": homes, "out": out}, open(sys.argv[1], "w"))
