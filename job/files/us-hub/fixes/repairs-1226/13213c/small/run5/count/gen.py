"""Invented Arkansas families with known relationships, their entries, and the amounts by the rules.

gen.py makes families.json (entries, truth, amounts by hand rules) and fuzz.yaml (cases that print the model's
amounts, because each expects -1). Everything is made up. The rules are written here from 20 CAR part 502 and
7 CFR 273, and none of the model's TEA code is used.
"""
import json, math, random, sys
from decimal import Decimal, ROUND_HALF_UP

R = random.Random(11393)
C = lambda x: Decimal(str(x))
def cents(x): return Decimal(x).quantize(Decimal("0.01"), ROUND_HALF_UP)
def dollars(x): return int(Decimal(x).quantize(Decimal("1"), ROUND_HALF_UP))

PAY = [0, 81, 162, 204, 247, 286, 331, 373, 415, 457]
LIMIT = {2022: 223, 2024: 513}; TRIGGER = {2022: 446, 2024: 1026}
SNAP = {  # Food and Nutrition Administration (USDA), maximum allotments, deductions, asset limits and income standards of fiscal years 2022 to 2025
    "2022 from October": dict(maxi=[0, 281, 516, 740, 939, 1116, 1339, 1480, 1691], add=211, std=[193, 193, 193, 193, 193, 225, 258], first=13590, more=4720, res=2750, res_ed=4250, mini=23),
    "2024 from October": dict(maxi=[0, 292, 536, 768, 975, 1158, 1390, 1536, 1756], add=220, std=[204, 204, 204, 204, 217, 254, 291], first=15060, more=5380, res=3000, res_ed=4500, mini=23),
    2022: dict(maxi=[0, 250, 459, 658, 835, 992, 1190, 1316, 1504], add=188, std=[177, 177, 177, 177, 184, 215, 246], first=12880, more=4540, res=2500, res_ed=3750, mini=20),
    2024: dict(maxi=[0, 291, 535, 766, 973, 1155, 1386, 1532, 1751], add=219, std=[198, 198, 198, 198, 208, 244, 279], first=14580, more=5140, res=2750, res_ed=4250, mini=23)}


def person(age, **k):
    age = min(age, 64)  # from 65 the model calculates SSI for somebody without income
    d = dict(age=age, id1=0, id2=0, own=0, ssi=False, support=0, wages=0, assets=0, cofa=False, dep=False, parents=[], step=[], relative=False)
    d.update(k); return d


# ---- the rules -------------------------------------------------------------------------------------------------
def tea(f, year, month):
    """20 CAR 502-402 (who), -403 (age), -407 (status), -417 (resources), -502 to -506 (income), -520 (amount)."""
    P = f["people"]
    status = lambda p: not p["cofa"] or (year, month) >= (2024, 3)
    kids = [i for i, p in enumerate(P) if p["age"] < 18 and not p["ssi"] and status(p)]
    if not kids: return 0, set()
    parents = {j for i in kids for j in P[i]["parents"] + P[i]["step"]}
    unit = set(kids) | {j for j in parents if not P[j]["ssi"] and status(P[j])}
    counts = unit | {j for j in parents if not P[j]["ssi"]}
    aside = 0
    alone = [i for i in kids if not P[i]["parents"] and not P[i]["step"]]
    if alone:  # one caretaker relative who is an adult without SSI joins, unless a parent is there
        care = [j for j, p in enumerate(P) if p["relative"] and not p["ssi"] and status(p) and j not in unit]
        if care: unit.add(care[0]); counts.add(care[0])
        for p in P:  # support for the children that a caretaker relative on SSI gets
            if p["relative"] and p["ssi"]: aside += C(p["support"]) / 12 * len(alone) / sum(q["age"] < 18 for q in P)
    earned = sum(C(P[j]["wages"]) for j in counts if P[j]["age"] >= 18)
    support = aside + sum(C(P[j]["support"]) / 12 for j in counts)
    # Support that a parent on SSI gets is for the children: equal parts for that parent's children under 18.
    for j, p in enumerate(P):
        if p["ssi"] and p["age"] >= 18 and p["support"] and j in parents:
            own = [i for i, q in enumerate(P) if q["age"] < 18 and j in q["parents"]] or [i for i, q in enumerate(P) if q["age"] < 18 and j in q["step"]]
            support += C(p["support"]) / 12 * len([i for i in own if i in kids]) / len(own)
    if cents(earned * C("0.8") + support) > LIMIT[year]: return 0, set()
    if sum(cents(C(P[j]["assets"])) for j in counts) > 3000: return 0, set()
    grant = PAY[min(len(unit), 9)]
    if cents(earned) >= TRIGGER[year]: grant = dollars(C(grant) / 2)
    return grant, unit


def snap(f, year, month, grants):
    """7 CFR 273.2(j)(2)(i), 273.8(b) and (e)(17), 273.9, 273.10(e). `grants`: {month: (grant, unit)} for the year.

    As in the model, the TEA income of a month is a twelfth of the year's grants, and residents from the Compact
    states aren't SNAP members in 2022 or 2024; their income counts pro rata.
    """
    P, s = f["people"], SNAP[year]
    grant, unit = grants[month]
    member = [not p["cofa"] for p in P]
    n = sum(member)
    if not n: return 0
    cash = [p["ssi"] or (grant > 0 and i in unit) for i, p in enumerate(P)]
    share = [1 if m else Decimal(n) / len(P) for m in member]
    aid = C(sum(g for g, _ in grants.values())) / 12
    earned = sum(C(p["wages"]) * w for p, w in zip(P, share))
    gross = earned + sum(C(p["support"]) / 12 * w for p, w in zip(P, share)) + aid
    net = dollars(max(gross - earned * C("0.2") - s["std"][min(n, 6)], 0))
    elderly_disabled = any(m and (p["ssi"] or p["age"] >= 60) for p, m in zip(P, member))
    guide = (s["first"] + s["more"] * (min(n, 8) - 1)) / 12
    limit = lambda rate: math.ceil(round(guide * rate, 2)) + max(n - 8, 0) * math.ceil(round(s["more"] / 12 * rate, 2))
    resources = sum(C(p["assets"]) for p, c in zip(P, cash) if not c)
    ordinary = net <= limit(1) and (elderly_disabled or gross <= limit(1.3) + C("0.004")) and resources <= (s["res_ed"] if elderly_disabled else s["res"])
    categorical = all(c for c, m in zip(cash, member) if m) and any(m for m in member)
    if not (ordinary or categorical): return 0
    top = s["maxi"][min(n, 8)] + max(n - 8, 0) * s["add"]
    return max(top - math.ceil(cents(net * C("0.3"))), s["mini"] if n <= 2 else 0)


# ---- the families ----------------------------------------------------------------------------------------------
WAGES = [0, 0, 0, 0, 400, 641.25, 641.26, 900, 1300, 1500, 1800, 2000, 2500, 3000]
ASSETS = [0, 0, 0, 0, 0, 0, 1000, 2600, 2900, 3000, 3000.01, 3500, 17000, 20000]
SUPPORT = [0, 0, 1200, 2400, 2676, 2688, 3600, 4800, 6156, 6168, 7200, 9600]
wages = lambda: R.choice(WAGES)
assets = lambda: R.choice(ASSETS)
support = lambda: R.choice(SUPPORT)
ELSE1, ELSE2 = 91, 92  # parents who live elsewhere


def ids_for(f, i, mode, elsewhere=ELSE1):
    """Enter the ids of person i: both parents, one of them, none. A parent elsewhere has an id of 91 and up."""
    p = f["people"][i]; own = [j + 1 for j in p["parents"]]
    full = (own + [elsewhere, elsewhere + 1])[:2]
    p["id1"], p["id2"] = {"both": (full[0], full[1]), "first": (full[0], 0), "second": (full[1], 0), "swap": (0, full[0]), "none": (0, 0)}[mode]


def count_own(f, share=1.0):
    P = f["people"]
    for j, p in enumerate(P):
        n = sum(j in q["parents"] for q in P)
        p["own"] = n if n and R.random() < share else 0


def base(kind, people, taxes, marital=None):
    return dict(kind=kind, people=people, taxes=taxes, marital=marital or [[i] for i in range(len(people))])


def single(kind="single parent"):
    a = R.randint(24, 52); n = R.choice([1, 1, 2, 2, 3])
    P = [person(a, wages=wages(), assets=assets(), support=support() if R.random() < .4 else 0)]
    for _ in range(n): P.append(person(R.randint(0, min(17, a - 15)), parents=[0], support=support() if R.random() < .2 else 0))
    f = base(kind, P, [list(range(n + 1))]); m = R.choice(["both", "first", "swap", "none"])
    for i in range(1, n + 1): ids_for(f, i, m)
    count_own(f, .6); return f


def ssi_parent():
    f = single("parent on SSI, support on the parent or the child"); P = f["people"]
    P[0]["ssi"] = True; P[0]["wages"] = 0
    who = R.choice([0, 0, 1]); P[0]["support"] = P[1]["support"] = 0; P[who]["support"] = R.choice(SUPPORT[2:])
    for q in P[2:]: q["support"] = 0
    if len(P) > 2 and R.random() < .6: P[2]["ssi"] = True; P[2]["support"] = support() if R.random() < .3 else 0; f["kind"] = "parent on SSI, one child on SSI, support"
    if len(P) == 2 and R.random() < .4 and 2 * P[1]["age"] <= P[0]["age"]: f["marital"] = [[0, 1]]; f["kind"] = "parent on SSI and child in one marital unit"
    return f


def ssi_with_other_parent():
    a = R.randint(26, 48); n = R.choice([1, 2, 3])
    P = [person(a, ssi=True, support=R.choice(SUPPORT[2:])), person(a + R.randint(-6, 6), wages=wages())]
    for _ in range(n): P.append(person(R.randint(0, a - 21 if a - 21 < 17 else 17), parents=[0, 1], ssi=R.random() < .25))
    joint = R.random() < .5
    f = base("parent on SSI beside the other parent", P, [list(range(n + 2))] if joint else [[0] + list(range(2, n + 2)), [1]], [[0, 1]] + [[i] for i in range(2, n + 2)] if joint else None)
    for i in range(2, n + 2): ids_for(f, i, R.choice(["both", "first"]))
    count_own(f); return f


def two_parents():
    a = R.randint(24, 48); b = a + R.randint(-9, 11); n = R.choice([1, 2]); w = wages()
    P = [person(a, assets=assets()), person(max(b, 20), wages=w, assets=assets() if R.random() < .3 else 0)]
    for _ in range(n): P.append(person(R.randint(0, max(0, min(17, min(P[0]["age"], P[1]["age"]) - 17))), parents=[0, 1]))
    m = R.choice(["first", "first", "swap", "both"]); same = R.random() < .3
    f = base("both parents, one id left out" if m != "both" else "both parents, both ids", P, [list(range(n + 2))] if same else [[0] + list(range(2, n + 2)), [1]])
    for i in range(2, n + 2): ids_for(f, i, m)
    count_own(f); return f


def older_father():
    a = R.randint(20, 36)
    P = [person(a), person(a + R.randint(12, 25), wages=wages()), person(R.randint(0, max(0, min(17, a - 17))), parents=[0, 1])]
    f = base("father 12 or more years older than the mother, one id left out", P, [[0, 2], [1]]); ids_for(f, 2, "first"); count_own(f); return f


def married():
    a = R.randint(24, 50); n = R.choice([1, 2, 3]); w = wages()
    P = [person(a, assets=assets()), person(max(18, a + R.randint(-8, 8)), wages=w)]
    for _ in range(n): P.append(person(R.randint(0, max(0, min(17, min(P[0]["age"], P[1]["age"]) - 17))), parents=[0, 1], support=0, ssi=R.random() < .1))
    f = base("married parents", P, [list(range(n + 2))], [[0, 1]] + [[i] for i in range(2, n + 2)]); m = R.choice(["both", "none"])
    for i in range(2, n + 2): ids_for(f, i, m)
    count_own(f, .7); return f


def stepfather():
    f = married(); f["kind"] = "married parent and stepparent"
    for p in f["people"][2:]: p["parents"] = [0]; p["step"] = [1]
    m = R.choice(["both", "first"]); 
    for i in range(2, len(f["people"])): ids_for(f, i, m)
    f["people"][0]["own"] = f["people"][1]["own"] = 0; count_own(f, .7); return f


def grown_sibling():
    a = R.randint(36, 56); g = R.randint(18, min(27, a - 16)); k = R.randint(max(0, g - 20), min(17, a - 15))
    P = [person(a, wages=R.choice([0, 0, 0, 400]), assets=assets()), person(k, parents=[0]), person(g, parents=[0], wages=wages(), assets=assets())]
    m = R.choice(["both", "first", "first", "none"]); f = base("grown sibling" + (", child without ids" if m == "none" else ""), P, [[0, 1], [2]])
    ids_for(f, 1, m); ids_for(f, 2, R.choice(["first", "both"]))
    if R.random() < .35: f["taxes"] = [[0, 1, 2]]; P[2]["dep"] = R.random() < .7; f["kind"] += ", one return"
    count_own(f, .5); return f


def daughter_with_child():
    a = R.randint(38, 58); g = R.randint(18, min(27, a - 16)); k = R.randint(1, min(17, a - 16)); t = R.randint(0, max(0, min(6, g - 16)))
    on_ssi = R.random() < .75
    P = [person(a, wages=R.choice([0, 0, 0, 400]), assets=R.choice([0, 0, 1000])), person(k, parents=[0]), person(g, parents=[0], wages=wages(), assets=assets()), person(t, parents=[2], ssi=on_ssi)]
    place = R.choice(["own", "own", "own", "grandparent", "one"]) 
    f = base("grown daughter with a child of her own " + ("on SSI" if on_ssi else "not on SSI"), P, {"own": [[0, 1], [2, 3]], "grandparent": [[0, 1, 3], [2]], "one": [[0, 1, 2, 3]]}[place])
    if place == "one": P[2]["dep"] = True
    f["kind"] += {"own": "", "grandparent": ", on the grandparent's return", "one": ", all on one return"}[place]
    ids_for(f, 1, R.choice(["first", "first", "swap", "both"])); ids_for(f, 2, R.choice(["first", "both", "none"]) if place == "own" else "first")
    ids_for(f, 3, R.choice(["second", "second", "both", "first"]), 95)
    count_own(f); return f


def two_families():
    """Both parents of a child, and a child of the father's own from before, who gets SSI or not."""
    f = two_parents(); P = f["people"]; mine = len(P)
    P[1]["age"] = max(P[1]["age"], 24); on_ssi = R.random() < .6
    P.append(person(R.randint(0, min(17, P[1]["age"] - 18)), parents=[1], ssi=on_ssi)); f["marital"].append([mine])
    next(t for t in f["taxes"] if 1 in t).append(mine); ids_for(f, mine, R.choice(["second", "second", "both", "first"]), 96)
    f["kind"] += ", father's other child " + ("on SSI" if on_ssi else "not on SSI"); count_own(f); return f


def grandparent():
    m = R.randint(15, 38); g = m + R.randint(15, 32); k = R.randint(0, max(0, min(17, m - 15)))
    P = [person(g, wages=wages(), assets=assets(), ssi=R.random() < .15), person(m, parents=[0], wages=R.choice([0, 0, 0, 400, 1500]) if m > 17 else 0), person(k, parents=[1], support=support() if R.random() < .2 else 0)]
    if P[0]["ssi"]: P[0]["wages"] = 0
    f = base("grandparent in the home" if m > 17 else "grandparent, mother under 18 and her child", P, [[0], [1, 2]]); ids_for(f, 1, R.choice(["none", "second", "first", "both"])); ids_for(f, 2, R.choice(["first", "first", "both"]), 93)
    count_own(f, .9); return f


def stepgrandparent():
    m = R.randint(24, 40); g = m + R.randint(3, 20); k = R.randint(0, max(0, min(17, m - 17)))
    P = [person(g, wages=wages(), own=1), person(m), person(k, parents=[1])]
    linked = R.random() < .3
    f = base("stepparent of the mother" + (", under 12 years older" if g - m < 12 else ", 12 or more years older") + (", named by an id" if linked else ""), P, [[0], [1, 2]])
    if linked: P[1]["id1"] = 1
    ids_for(f, 2, R.choice(["first", "both"]), 93); P[1]["own"] = R.choice([0, 1]); return f


def aunt():
    m = R.randint(22, 42); a = R.randint(20, 48); k = R.randint(0, max(0, min(17, m - 16)))
    P = [person(m), person(k, parents=[0]), person(a, wages=wages(), assets=assets())]; taxes = [[0, 1], [2]]
    kind = "aunt or uncle without a child"
    if a >= 24 and R.random() < .7:
        c = R.randint(0, a - 17); on_ssi = c < 18 and R.random() < .5
        P.append(person(c, parents=[2], ssi=on_ssi)); taxes = [[0, 1], [2, 3]] if c < 18 else [[0, 1], [2], [3]]
        kind = "aunt or uncle with a child " + ("of 18 or more" if c >= 18 else "on SSI" if on_ssi else "not on SSI")
    f = base(kind, P, taxes); ids_for(f, 1, R.choice(["first", "both"]))
    if R.random() < .5: P[0]["id1"] = P[2]["id1"] = 97
    if len(P) == 4: ids_for(f, 3, R.choice(["second", "first", "both", "none"] if P[3]["age"] < 18 else ["second", "first", "none"]), 94)
    count_own(f); return f


def partner():
    m = R.randint(22, 46); b = max(19, m + R.randint(-10, 11)); k = R.randint(0, max(0, min(17, m - 16)))
    P = [person(m), person(k, parents=[0]), person(b, wages=wages(), assets=assets())]; taxes = [[0, 1], [2]]; kind = "partner without a child"
    if b >= 22 and R.random() < .6:
        P.append(person(R.randint(0, min(17, b - 17)), parents=[2], ssi=R.random() < .5)); taxes = [[0, 1], [2, 3]]; kind = "partner with a child " + ("on SSI" if P[3]["ssi"] else "not on SSI")
    f = base(kind, P, taxes); ids_for(f, 1, R.choice(["first", "both"]))
    if len(P) == 4: ids_for(f, 3, R.choice(["second", "first", "both"]), 94)
    count_own(f); return f


def caretaker():
    g = R.randint(45, 68); n = R.choice([1, 2])
    P = [person(g, wages=R.choice([0, 0, 300, 600, 1500]), assets=assets(), relative=True)] + [person(R.randint(0, 17), support=support() if R.random() < .3 else 0) for _ in range(n)]
    f = base("grandparent raising a child whose parents live elsewhere", P, [list(range(n + 1))])
    for q in P[1:]: q["id1"], q["id2"] = 91, 92
    if R.random() < .3:
        P[0].update(ssi=True, wages=0, support=support())
        for q in P[1:]: q["support"] = 0
        f["kind"] = "grandparent on SSI raising a child whose parents live elsewhere, support on the grandparent"
    return f


def compact():
    a = R.randint(26, 50); n = R.choice([1, 2])
    P = [person(a, cofa=R.random() < .5, wages=R.choice([0, 0, 0, 500]), assets=R.choice([0, 0, 2900, 3000, 3000.01]))] + [person(R.randint(0, min(17, a - 17)), parents=[0], cofa=R.random() < .6) for _ in range(n)]
    taxes = [list(range(n + 1))]; kind = "resident from a Compact state"
    if a >= 38 and R.random() < .6:
        P.append(person(R.randint(18, min(27, a - 17)), parents=[0], wages=R.choice([0, 0, 1500, 3000]), assets=R.choice([0, 2600, 17000, 20000]))); taxes.append([n + 1]); kind += " with a grown sibling"
    if not any(p["cofa"] for p in P): P[1]["cofa"] = True
    f = base(kind, P, taxes); m = R.choice(["first", "both"])
    for i in range(1, len(P)): ids_for(f, i, m)
    count_own(f, .5); return f


def one_marital_unit():
    a = R.randint(24, 50); k = R.randint(0, min(17, a - 15))
    P = [person(a, wages=wages(), assets=assets()), person(k, parents=[0])]
    f = base("parent and child in one marital unit" + ("" if 2 * k <= a else ", child over half as old"), P, [[0, 1]], [[0, 1]]); ids_for(f, 1, R.choice(["none", "none", "first"]))
    if P[1]["id1"]: f["kind"] = "parent and child in one marital unit, with an id"
    count_own(f, .5); return f


def three_generations():
    """A grown daughter and her child on SSI, a younger child whose sister might be the mother by age, and an own brother or sister."""
    f = daughter_with_child(); P = f["people"]
    P.append(person(R.randint(18, 30), parents=[0], wages=wages())); f["taxes"].append([4]); f["marital"].append([4])
    ids_for(f, 4, R.choice(["first", "none"])); f["kind"] = "grown daughter with a child and a grown brother"; count_own(f); return f


KINDS = [(single, 5), (ssi_parent, 10), (ssi_with_other_parent, 6), (two_parents, 9), (two_families, 5), (older_father, 3), (married, 4), (stepfather, 3), (grown_sibling, 10), (daughter_with_child, 14), (grandparent, 9),
         (stepgrandparent, 4), (aunt, 7), (partner, 6), (caretaker, 3), (compact, 8), (one_marital_unit, 4), (three_generations, 4)]


def entries(p, name, pid, year):
    e = [f"age: {p['age']}", f"person_id: {pid}"]
    for key, field in (("parent_1_id", "id1"), ("parent_2_id", "id2"), ("own_children_in_household", "own"), ("child_support_received", "support"), ("bank_account_assets", "assets")):
        if p[field]: e.append(f"{key}: {p[field]}")
    if p["wages"]: e.append(f"employment_income_before_lsr: {round(p['wages'] * 12, 2)}")
    if p["ssi"]: e.append(f"receives_ssi: {{{year}: true}}")
    if p["dep"]: e.append("is_tax_unit_dependent: true")
    if p["cofa"]: e += ["immigration_status: COFA_RESIDENT", "years_since_us_entry: 1"]
    return f"      {name}: {{{', '.join(e)}}}"


def yaml_input(fams, year):
    people, groups = [], {k: [] for k in ("tax_units", "marital_units", "families", "spm_units", "households")}
    for h, f in fams:
        names = [f"p{h}_{i}" for i in range(len(f["people"]))]
        people += [entries(p, n, i + 1, year) for i, (p, n) in enumerate(zip(f["people"], names))]
        for key, sets in (("tax_units", f["taxes"]), ("marital_units", f["marital"]), ("families", [range(len(names))]), ("spm_units", [range(len(names))])):
            for u, members in enumerate(sets): groups[key].append(f"      {key[0]}{h}_{u}: {{members: [{', '.join(names[i] for i in members)}]}}")
        groups["households"].append(f"      h{h}: {{members: [{', '.join(names)}], state_code: AR}}")
    return "    people:\n" + "\n".join(people) + "\n" + "".join(f"    {k}:\n" + "\n".join(v) + "\n" for k, v in groups.items())


def main():
    fams = []
    for year, number in ((2024, 5000), (2022, 1000)):
        makers = [k for k, w in KINDS for _ in range(w) if year == 2024 or k is not compact]
        for _ in range(number):
            f = R.choice(makers)(); f["year"] = year
            assert sorted(i for t in f["taxes"] for i in t) == list(range(len(f["people"]))) == sorted(i for t in f["marital"] for i in t), f
            grants = {m: tea(f, year, m) for m in range(1, 13)}
            f["law"] = dict(tea1=grants[1][0], tea7=grants[7][0], snap1=snap(f, year, 1, grants), snap7=snap(f, year, 7, grants), unit7=sorted(grants[7][1]))
            fams.append(f)
    json.dump(fams, open("families.json", "w"))
    cases, size = [], 500
    for start in range(0, len(fams), size):
        part = list(enumerate(fams))[start:start + size]; year = part[0][1]["year"]; text = yaml_input(part, year)
        for var, month in (("ar_tea", 1), ("ar_tea", 7), ("snap", 1), ("snap", 7)):
            cases.append(f"- name: FAMILIES {start} {var} {month}\n  period: {year}-01\n  input:\n{text}  output:\n    {var}: {{{year}-{month:02d}: {[-1] * len(part)}}}\n")
    open("fuzz.yaml", "w").write("\n".join(cases))
    print(len(fams), "families,", len(cases), "cases,", sum(map(len, cases)) // 1000, "kB")


if __name__ == "__main__":
    main()
