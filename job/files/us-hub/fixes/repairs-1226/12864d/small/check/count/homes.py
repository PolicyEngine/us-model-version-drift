"""My own homes and my own amounts for the check of ba29dc68f5. Rules from Sections 3.2-3.4, 4.4, 4.7, 6 and 8.3-8.11; tables read from the PDFs."""
import itertools, json, pathlib, random
T = {int(y): t for y, t in json.loads((pathlib.Path(__file__).resolve().parent / "tables.json").read_text()).items()}
R = random.Random(27122026)
PLACES = ["is_incarcerated", "is_in_medicaid_facility", "is_in_residential_care_facility"]
FUEL = dict(NATURAL_GAS="gas_expense", ELECTRICITY="pre_subsidy_electricity_expense", PROPANE="bottled_gas_expense", FUEL_OIL="fuel_oil_expense", WOOD="wood_expense")
def person(age, pay=0, **k):
    p = dict(age=age, pay=pay, ss=0, ssdi=0, self=0, support=0, waiver=0, legal=True, status="CITIZEN", school=False, college=False, dep=age < 18, foster=False, place=None, veteran=False, pregnant=False, part=None); p.update(k)
    if p["status"] in ("UNDOCUMENTED", "DACA", "TPS"): p["legal"] = False
    return p
dollars = lambda lo, hi: 100 * R.randrange(lo, hi)
def adult(lo=22, hi=59, top=480):
    p = person(R.randrange(lo, hi), R.choice([0, dollars(10, top), dollars(10, top), dollars(100, 380)]))
    if R.random() < .05: p["veteran"] = True
    if R.random() < .05: p["support"] = dollars(5, 50)
    if R.random() < .05: p["self"] = dollars(5, 200)
    if R.random() < .06: p.update(status="UNDOCUMENTED", legal=False)
    if R.random() < .04 and p["age"] < 45: p["pregnant"] = True
    return p
def kids(w=(3, 3, 2, 1)): return [person(R.randrange(0, 18)) for _ in range(R.choices(range(4), w)[0])]
def exch(**k):
    s = dict(status=R.choices(["UNDOCUMENTED", "DACA", "TPS"], [8, 1, 1])[0]); s.update(dict(college=True) if R.random() < .65 else dict(school=True)); a = R.randrange(18, 28) if s.get("college") else R.choice([17, 18, 18, 19, 20]); s.update(k)
    return person(a, R.choice([0, dollars(10, 240), dollars(10, 240)]), **dict(dict(dep=False), **s))
def near():
    """one entry away from a possible exchange student"""
    p = exch(); w = R.randrange(4)
    if w == 0: p.update(status="CITIZEN", legal=True)
    elif w == 1: p.update(status="LEGAL_PERMANENT_RESIDENT", legal=True)
    elif w == 2: p.update(school=False, college=False)
    else: p.update(school=False, college=True, dep=True, age=max(p["age"], 18))
    return p
def old(): return person(R.randrange(60, 88), R.choice([0, 0, dollars(20, 120)]), ss=dollars(60, 300)) if R.random() < .7 else person(R.randrange(25, 59), 0, ssdi=dollars(70, 230))
def carer(): w = dollars(50, 400); return person(R.randrange(20, 59), w, waiver=w)
UNITS = {
    "family": lambda: [adult()] + ([adult()] if R.random() < .35 else []) + kids(), "single": lambda: [adult()], "old": lambda: [old()] + ([old()] if R.random() < .2 else []),
    "student": lambda: [exch()], "two students": lambda: [exch(), exch()], "near": lambda: [near()], "student and near": lambda: [exch(), near()], "student with a child": lambda: [exch(), person(R.randrange(0, 6))],
    "foster child": lambda: [adult()] + kids((3, 2, 1, 0)) + [person(R.randrange(0, 18), foster=True)], "away": lambda: [adult(), person(R.randrange(22, 59), R.choice([0, dollars(20, 300)]), place=R.choice(PLACES))] + kids((3, 2, 1, 0)),
    "waiver": lambda: [old(), carer()], "youth": lambda: [person(R.randrange(18, 21), R.choice([0, dollars(10, 200)]), foster=True)] + ([person(R.randrange(0, 3))] if R.random() < .3 else []),
    "part of a year": lambda: [adult(), person(R.randrange(22, 59), R.choice([0, dollars(20, 300)]), place=R.choice(PLACES), part=R.randrange(1, 9))],
}
def home(year, part=True):
    while True:
        h = draw(year)
        if part or not any(p["part"] is not None for u in h["units"] for p in u["people"]): return h
def minor_pays(h): return any(all(p["age"] < 18 for p in u["people"]) and (u["heat"] or u["elec"] or u["rent"]) for u in h["units"])
def draw(year):
    base = R.choices(["family", "single", "old", "foster child", "away", "waiver", "part of a year"], [34, 22, 10, 10, 10, 8, 6])[0]; k = [base]
    if R.random() < .62: k.append(R.choices(["student", "two students", "student and near", "student with a child"], [68, 20, 6, 6])[0])
    if R.random() < .45: k.append(R.choices(["single", "family", "near", "old", "youth", "foster child", "student"], [32, 14, 24, 10, 6, 6, 8])[0])
    if len(k) == 1 and R.random() < .6: k.append(R.choice(["single", "near", "family"]))
    people = [UNITS[n]() for n in k]; fuel = R.choices(list(FUEL), [46, 24, 14, 6, 10])[0]; dw = R.choices(["SINGLE_FAMILY", "MOBILE_HOME", "MULTI_UNIT"], [55, 15, 30])[0]; rent = R.random() < .1
    who = R.choices(["first", "each", "split", "second bill"], [45, 15, 15, 25])[0]; heat, elec = R.randrange(300, 2500), R.randrange(300, 2500); U = []
    for i, p in enumerate(people):
        u = dict(people=p, fuel=fuel, dw=dw, heat=0, elec=0, rent=0)
        if rent:
            if i == 0 or R.random() < .4: u["rent"] = dollars(24, 90)
        else:
            if who == "each" or i == 0: u["heat"] = heat + 7 * i
            if who == "each" or (who == "split" and i == len(people) - 1) or (who != "split" and i == 0): u["elec"] = elec + 7 * i
            if who == "second bill" and i == len(people) - 1: u["elec"] = max(u["elec"], R.randrange(50, 900))
            if fuel == "ELECTRICITY" and u["heat"]: u["elec"] = u["heat"]
        U.append(u)
    if R.random() < .12 and len(U) > 1: R.choice(U)["dw"] = R.choice(["SINGLE_FAMILY", "MOBILE_HOME", "MULTI_UNIT"])
    return dict(year=year, units=U, rent=rent)
# ---- amounts by hand
def money(p, stipend_out):
    o = 0
    if p["age"] >= 18 and not (p["dep"] and (p["school"] or (p["college"] and p["age"] <= 23))): o = max(p["pay"], 0) + max(p["self"], 0) - (min(p["waiver"], p["pay"]) if stipend_out else 0)
    return round(100 * (o + p["ss"] + p["ssdi"] - p["support"]))
def weak(p, y): return p["age"] >= 60 or p["age"] <= 5 or p["ssdi"] > 0 or p["veteran"] or (p["pregnant"] and y <= 2026)
def heats(u): return u["heat"] > 0 or (u["fuel"] == "ELECTRICITY" and u["elec"] > 0)  # in an all-electric home the electricity bill is the heating bill
def one_award(y, people, units, rent, stipend_out, reported=None):
    """one household: these people, and the SPM units whose bills it can bring"""
    size = sum(p["legal"] for p in people) + sum(p["pregnant"] for p in people if y <= 2026)
    if not any(p["legal"] for p in people): return 0
    if size > 10: return None
    cents = max(sum(money(p, stipend_out) for p in people), 0); t = T[y]
    if cents > 100 * t["limit"][size - 1]: return 0
    band = 0 if cents <= 400 * t["low"][size - 1] else 1 if cents <= 400 * t["mid"][size - 1] else 2; v = 2 if any(weak(p, y) for p in people) else 0
    if rent: return (25 * (2 + v) + 50) if any(u["rent"] >= 12 for u in units) else 0
    pts = ((9, 5, 2) if y > 2025 else (6, 4, 2))[band]; dw = min(dict(SINGLE_FAMILY=3, MOBILE_HOME=2, MULTI_UNIT=1)[u["dw"]] for u in (reported or units)); f = units[0]["fuel"]
    fuel = 6 if f in ("PROPANE", "FUEL_OIL", "WOOD") else 1 if y > 2025 else 0
    return (25 * (pts + dw + fuel + v) if any(heats(u) for u in units) else 0) + (((125, 100, 50) if y > 2025 else (100, 75, 50))[band] if any(u["elec"] > 0 for u in units) else 0)
def alone(h): return [one_award(h["year"], u["people"], [u], h["rent"], False) if any(p["age"] >= 18 for p in u["people"]) else 0 for u in h["units"]]
def maybe_student(p): return not p["legal"] and (p["school"] or (p["college"] and not p["dep"]))
def out(p): return (p["age"] < 18 and p["foster"]) or (p["age"] >= 18 and p["place"] is not None and p["part"] is None)
def open_kinds(h):
    U = h["units"]; st = [all(maybe_student(p) for p in u["people"]) for u in U]; E = [(i, p) for i, u in enumerate(U) for p in u["people"]]; K = set()
    if any(p["part"] is not None for i, p in E): K.add("part of the year")
    if any(st[i] and p["age"] >= 18 for i, p in E): K.add("student")
    y = any(p["age"] >= 18 and p["foster"] and not any(q["age"] >= 18 and not q["foster"] for q in U[i]["people"]) for i, p in E)
    if y and any(p["age"] >= 18 and not p["foster"] for i, p in E): K.add("foster youth")
    ok = lambda i, p: not out(p) and not st[i] and not p["waiver"]
    if any(ok(i, p) and p["age"] >= 18 and (p["pay"] > 0 or p["self"] > 0) and any(j != i and ok(j, q) and (q["age"] >= 60 or q["ssdi"] > 0) for j, q in E) for i, p in E): K.add("caregiver")
    return K
def settled_law(h):
    U = h["units"]; keep = [i for i, u in enumerate(U) if not all(maybe_student(p) for p in u["people"])]; people = [p for i in keep for p in U[i]["people"] if not out(p)]
    if not any(p["age"] >= 18 for p in people): return "nobody"
    return one_award(h["year"], people, [U[i] for i in keep], h["rent"], True, U)
def student_readings(h):
    """a home whose only open question is the student: (award if on exchange, award if roommates)"""
    U = h["units"]; st = [all(maybe_student(p) for p in u["people"]) for u in U]; a = [p for i, u in enumerate(U) for p in u["people"] if not st[i] and not out(p)]; b = [p for u in U for p in u["people"] if not out(p)]
    return one_award(h["year"], a, [u for i, u in enumerate(U) if not st[i]], h["rent"], True, U), one_award(h["year"], b, U, h["rent"], True)
def case(homes, year, name, output=None):
    monthly = any(p["part"] is not None for h in homes for u in h["units"] for p in u["people"])  # an input has one form for everybody
    pe, tu, su, hh = {}, {}, {}, {}; i = j = t = 0
    for k, h in enumerate(homes, 1):
        ids = []
        for u in h["units"]:
            j += 1; mine = []; first = None
            for p in u["people"]:
                i += 1; n = f"p{i}"; mine.append(n)
                d = dict(age=p["age"], employment_income=p["pay"], self_employment_income=p["self"], social_security_retirement=p["ss"], social_security_disability=p["ssdi"], child_support_expense=p["support"], qualified_medicaid_waiver_payments=p["waiver"], immigration_status=p["status"], is_in_secondary_school=p["school"], is_full_time_college_student=p["college"], is_tax_unit_dependent=p["dep"], is_in_foster_care=p["foster"], is_veteran=p["veteran"], is_pregnant=p["pregnant"], is_disabled=p["ssdi"] > 0, ssi=0, receives_ssi=False, receives_medicaid=False, medicare_part_b_premium=0, rent=0)
                if p["place"]: d[p["place"]] = True if not monthly else {f"{year}-{m:02d}": p["part"] is None or m <= p["part"] for m in range(1, 13)}
                pe[n] = d
                if first and p["dep"]: tu[first]["members"].append(n)
                else:
                    t += 1; tu[f"t{t}"] = dict(members=[n]); first = first or f"t{t}"
            pe[mine[0]]["rent"] = u["rent"]; s = dict(members=mine, heating_type=u["fuel"], in_eap_dwelling_type=u["dw"]); s["pre_subsidy_electricity_expense"] = u["elec"]
            if u["heat"]: s[FUEL[u["fuel"]]] = u["heat"]
            su[f"s{j}"] = s; ids += mine
        hh[f"h{k}"] = dict(members=ids, state_code="IN", tenant_pays_utilities=not h["rent"])
    c = dict(name=name, period=year, input=dict(people=pe, tax_units=tu, spm_units=su, households=hh))
    if output is not None: c["output"] = output
    return c
def show(h):
    P = lambda p: " ".join([str(p["age"])] + [f"{a}={v}" for a, v in p.items() if a not in ("age", "legal") and v not in (0, False, None, "CITIZEN")])
    return " || ".join(" + ".join(P(p) for p in u["people"]) + f" [{u['fuel']} {u['heat']} {u['elec']} {u['dw']} rent {u['rent']}]" for u in h["units"])
