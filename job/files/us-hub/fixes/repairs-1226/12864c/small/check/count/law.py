"""Second, separate calculator of the Indiana award from the printed tables, a draw of mixed homes, and the comparison. Counts only, at most 120 homes shown."""
import collections, itertools, random
LOW = {2026: [4194, 5485, 6775, 8066, 9357, 10647, 10889, 11131, 11373, 11615], 2027: [4329, 5661, 6993, 8325, 9657, 10990, 11239, 11489, 11739, 11989]}
MID = {2026: [6291, 8227, 10163, 12099, 14035, 15971, 16334, 16697, 17060, 17423], 2027: [6494, 8492, 10490, 12488, 14486, 16485, 16859, 17234, 17609, 17983]}
TOP = {2026: [33556, 43882, 54207, 64533, 74857, 85183, 87119, 89055, 90991, 92927], 2027: [34635, 45292, 55950, 66607, 77263, 87921, 89919, 91917, 93915, 95914]}
FUEL = {"NATURAL_GAS": (1, "gas_expense"), "ELECTRICITY": (1, "pre_subsidy_electricity_expense"), "PROPANE": (6, "bottled_gas_expense"), "WOOD": (6, "wood_expense")}
ROOF = {"SINGLE_FAMILY": 3, "MOBILE_HOME": 2, "MULTI_UNIT": 1}
R = random.Random(271226)
def person(age, pay=0, **k): return dict(dict(age=age, pay=pay, ss=0, ssdi=0, foreign=False, high=False, college=False, dep=False, foster=False, prison=False, vet=False), **k)
def pays(top): return R.choice([0, 0, 1]) and 0 if R.random() < .25 else 100 * R.randrange(10, top // 100)
def draw_unit(kind):
    a = lambda top=46000: person(R.randrange(22, 59), pays(top))
    if kind == "family": return [a()] + ([a(30000)] if R.random() < .3 else []) + [person(R.randrange(0, 18)) for _ in range(R.choice([0, 1, 1, 2]))] + ([person(R.randrange(0, 17), foster=True)] if R.random() < .15 else [])
    if kind == "single": return [a()]
    if kind == "older": return [person(R.randrange(60, 90), 0, ss=100 * R.randrange(60, 300))] if R.random() < .6 else [person(R.randrange(25, 59), 0, ssdi=100 * R.randrange(60, 240))]
    if kind == "college": return [person(R.randrange(18, 28), pays(26000), college=True, foreign=R.random() < .8, dep=R.random() < .12)]
    if kind == "two students": return [person(R.randrange(18, 22), pays(20000), **{w: True}, foreign=True) for w in R.choice([("college", "college"), ("high", "high"), ("college", "high")])]
    if kind == "high": return [person(R.randrange(16, 20), pays(20000), high=True, foreign=R.random() < .85)]
    if kind == "family with a student": return draw_unit("family") + [person(R.randrange(18, 23), pays(26000), foreign=True, **{R.choice(["college", "high"]): True})]
    if kind == "foster youth": return [person(R.randrange(18, 21), pays(28000), foster=True)]
    if kind == "foster youth and child": return [person(R.randrange(18, 21), pays(28000), foster=True)] + [person(R.randrange(0, 4)) for _ in range(R.choice([1, 1, 2]))]
    if kind == "foster youth and partner": return [person(R.randrange(18, 21), pays(28000), foster=True), person(R.randrange(18, 24), pays(28000))] + ([person(1)] if R.random() < .4 else [])
    if kind == "family with a foster youth": return draw_unit("family") + [person(R.randrange(18, 21), pays(28000), foster=True)]
    if kind == "foster child with a baby": return [person(17, foster=True), person(R.randrange(0, 2))]
    if kind == "prison": return [person(R.randrange(20, 70), pays(30000), prison=True)]
GUESTS = ["single", "single", "family", "older", "college", "college", "college", "two students", "high", "high", "foster youth", "foster youth and child", "foster youth and child", "foster youth and partner", "foster child with a baby", "prison"]
def draw_home(year):
    first = R.choices(["family", "single", "older", "family with a student", "family with a foster youth"], [50, 20, 12, 9, 9])[0]
    kinds = [first] + [R.choice(GUESTS) for _ in range(R.choices([1, 2, 3], [62, 32, 6])[0])]; units = [draw_unit(k) for k in kinds]
    fuel = R.choices(list(FUEL), [50, 25, 15, 10])[0]; way = R.choices(["first", "split", "each", "rent"], [66, 12, 12, 10])[0]; heat, elec = R.randrange(300, 2400), R.randrange(300, 2400)
    if way == "split" and fuel == "ELECTRICITY": way = "first"
    bills = [[0, 0, 0] for _ in units]
    if way == "rent":
        for i in range(len(units)): bills[i][2] = 100 * R.randrange(10, 90) if i == 0 or R.random() < .4 else 0
    else:
        bills[0][0] = heat; bills[1 if way == "split" else 0][1] = elec
        if way == "each":
            for i in range(1, len(units)): bills[i][:2] = [R.randrange(300, 2400), R.randrange(300, 2400)]
        if fuel == "ELECTRICITY":
            for b in bills: b[1] = b[0] = max(b[:2])
    for i, u in enumerate(units):
        if not any(p["age"] >= 18 for p in u) or any(p["prison"] for p in u): bills[i] = [0, 0, 0]
    return dict(year=year, kinds=kinds, units=units, bills=bills, fuel=fuel, roof=R.choice(list(ROOF)), rent=way == "rent")
def income(p, stipend=False):
    w = p["pay"] if p["age"] >= 18 and not stipend and not (p["dep"] and (p["high"] or p["college"] and p["age"] <= 23)) else 0
    return w + p["ss"] + p["ssdi"]
def award(h, members, payers, stipends=()):
    """members: persons who count; payers: numbers of the SPM units that can bring a bill"""
    y = h["year"]; size = sum(not p["foreign"] for p in members)
    if not size: return 0
    if size > 10: return None
    inc = sum(income(p, id(p) in stipends) for p in members); k = size - 1
    if inc > TOP[y][k]: return 0
    band = 0 if inc <= 4 * LOW[y][k] else 1 if inc <= 4 * MID[y][k] else 2
    v = 2 if any(p["age"] >= 60 or p["age"] <= 5 or p["ssdi"] or p["vet"] for p in members) else 0; b = [h["bills"][i] for i in payers]
    if h["rent"]: return (25 * (2 + v) + 50) if any(x[2] for x in b) else 0
    return (25 * ((9, 5, 2)[band] + ROOF[h["roof"]] + FUEL[h["fuel"]][0] + v) if any(x[0] for x in b) else 0) + ((125, 100, 50)[band] if any(x[1] for x in b) else 0)
grown = lambda p: p["age"] >= 18
def main_law(h): return [award(h, u, [i]) if any(grown(p) for p in u) else 0 for i, u in enumerate(h["units"])]
def readings(h):
    """every reading that the entries allow -> {what is assumed: lawful award}. The first is everybody a roommate."""
    every = [(p, i) for i, u in enumerate(h["units"]) for p in u]; gone = {id(p) for p, i in every if p["prison"] or (p["foster"] and not grown(p))}
    ask = [("student", p) for p, i in every if id(p) not in gone and p["foreign"] and (p["high"] or p["college"])] + [("youth", p) for p, i in every if id(p) not in gone and p["foster"]]
    kids = [("youth's child", p) for p, i in every if not grown(p) and not p["foster"] and any(q["foster"] for q in h["units"][i]) and not any(grown(q) and not q["foster"] for q in h["units"][i])]
    needs = [p for p, i in every if id(p) not in gone and (p["age"] >= 60 or p["ssdi"])]
    care = [("stipend", p) for p, i in every if id(p) not in gone and grown(p) and p["pay"] and any(q is not p for q in needs)]
    A = ask + kids + care; out = {}; where = {id(p): i for p, i in every}; number = {id(p): n for n, (p, i) in enumerate(every, 1)}
    if len(A) > 7: return None
    for c in itertools.product((0, 1), repeat=len(A)):
        off = {id(p) for (w, p), x in zip(A, c) if x and w != "stipend"} | gone
        # an own child stays out only with the youth whose child it is
        if any(id(p) in off and id(p) not in gone and any(q["foster"] and id(q) not in off for q in h["units"][where[id(p)]]) for w, p in kids): continue
        st = {id(p) for (w, p), x in zip(A, c) if x and w == "stipend"}
        mem = [p for p, i in every if id(p) not in off]
        if not any(grown(p) for p in mem): continue
        guests = {id(p) for (w, p), x in zip(A, c) if x and w == "student"}
        out[tuple(f"{w} {number[id(p)]} {'out' if w != 'stipend' else 'not counted'}" for (w, p), x in zip(A, c) if x)] = award(h, mem, [i for i, u in enumerate(h["units"]) if any(grown(p) and id(p) not in guests for p in u)], st)
    return out
def features(h):
    """what in the home the entries do not settle, or settle in a way that the description names"""
    f = set(); U = h["units"]; alone = lambda u: len(u) == 1
    for i, u in enumerate(U):
        for p in u:
            if p["foreign"] and (p["high"] or p["college"]) and not p["prison"]:
                paid = any(h["bills"][i][:2])
                if p["high"] and all(q["high"] and q["foreign"] for q in u): f.add("student in secondary school, own unit")
                elif p["college"] and alone(u) and not p["dep"] and not paid: f.add("college student, alone, no bill")
                elif p["college"] and alone(u): f.add("college student with a bill" if paid else "college student who is a dependent")
                elif all((q["high"] or q["college"]) and q["foreign"] for q in u): f.add("two students share a unit")
                else: f.add("student in a family's unit")
            if p["foster"] and grown(p):
                rest = [q for q in u if grown(q) and not q["foster"]]
                f.add("foster youth without another adult" if not rest else "foster youth in a family's unit" if any(q["age"] > 23 for q in rest) else "foster youth with a partner")
        if any(p["foster"] and not grown(p) for p in u) and not any(grown(p) for p in u): f.add("foster child with a baby")
    away = lambda p, i: p["prison"] or (p["foster"] and not grown(p))
    E = [(p, i) for i, u in enumerate(U) for p in u if not away(p, i)]
    pairs = [i == j for p, i in E for q, j in E if grown(p) and p["pay"] and (q["age"] >= 60 or q["ssdi"]) and q is not p]
    if pairs: f.add("possible caregiver in one unit" if all(pairs) else "possible caregiver")
    return f
def case(homes, year, name):
    pe, tu, su, hh = {}, {}, {}, {}; n = t = s = 0
    for k, h in enumerate(homes):
        ev = []
        for u, b in zip(h["units"], h["bills"]):
            ids = []
            for p in u:
                n += 1; q = f"p{n}"; ids.append(q); d = dict(age=p["age"], employment_income=p["pay"], social_security_retirement=p["ss"], social_security_disability=p["ssdi"], immigration_status="UNDOCUMENTED" if p["foreign"] else "CITIZEN", is_in_secondary_school=p["high"], is_full_time_college_student=p["college"],
                    is_in_foster_care=p["foster"], is_incarcerated=p["prison"], rent=0, ssi=0, medicare_part_b_premium=0, is_tax_unit_dependent=p["dep"] or (not grown(p)))
                pe[q] = d
                if grown(p) or len(ids) == 1: t += 1; tu[f"t{t}"] = dict(members=[q]); d["is_tax_unit_dependent"] = p["dep"]
                else: tu[f"t{t}"]["members"].append(q)
            s += 1; x = dict(members=ids, heating_type=h["fuel"], in_eap_dwelling_type=h["roof"])
            if b[2]: pe[ids[0]]["rent"] = b[2]
            if b[0]: x[FUEL[h["fuel"]][1]] = b[0]
            if b[1]: x["pre_subsidy_electricity_expense"] = b[1]
            su[f"s{s}"] = x; ev += ids
        hh[f"h{k}"] = dict(members=ev, state_code="IN", tenant_pays_utilities=not h["rent"])
    return dict(name=name, period=year, input=dict(people=pe, tax_units=tu, spm_units=su, households=hh))
def show(h): return " || ".join(" + ".join(" ".join([str(p["age"])] + [f"{k}={v}" for k, v in p.items() if v and k != "age"]) for p in u) + f" {b}" for u, b in zip(h["units"], h["bills"])) + f" [{h['fuel']} {h['roof']}{' rent' if h['rent'] else ''}]"
