"""Made-up Massachusetts homes with a child in care, their entries, and the year's aid by law from the facts: 606 CMR 10.02 (parent, family) and 10.04(2)(a)3, the manual's four weeks and one twelfth, the parent fee charts and income tables. Imports nothing of the model.
A person: age, unit (tax return), role H/S/D, mar (marriage), pay (a year), hrs, stu, win (prize), when (in, out), inst (installments a month), days (in care), kids (places of the own children at home, facts), own, p1, p2, isp (entries)."""
import math, random
FPG = {2024: (15060, 5380), 2025: (15650, 5500), 2026: (15960, 5680)}          # guidelines in effect on October 1
WIDTH = {2: (218, 231), 3: (268, 283), 4: (317, 336), 5: (367, 389), 6: (417, 442), 7: (412, 438), 8: (408, 434)}
FULL = {2: (7595, 7994, 8273), 3: (9382, 9874, 10219), 4: (11169, 11755, 12166), 5: (12956, 13636, 14112), 6: (14743, 15517, 16059), 7: (15078, 15869, 16424), 8: (15413, 16222, 16789)}
HALF = {2: (4468, 4702, 4866), 3: (5519, 5808, 6011), 4: (6570, 6915, 7156), 5: (7621, 8021, 8301), 6: (8672, 9128, 9446), 7: (8870, 9335, 9661), 8: (9067, 9542, 9876)}
SHARE = {1: 1.0, 28: .156, **{n: round(.04 + .0045 * (n - 2), 4) for n in range(2, 28)}}
COST = 1100


def P(age, unit="F", role="H", **k):
    d = dict(age=age, unit=unit, role=role, mar=None, pay=0, hrs=0, stu=False, win=0, when="in", inst=0, days=0, kids=[], own=0, p1=0, p2=0, isp=None); d.update(k)
    if role != "D" and not d["pay"] and not d["stu"] and age < 65: d["stu"] = True
    if d["pay"] and not d["hrs"]: d["hrs"] = 35
    return d


def K(age=3, unit="F", days=20, **k): return P(age, unit, "D", days=days, **k)


NEW = {2: 240, 3: 294, 4: 349, 5: 403, 6: 458, 7: 454, 8: 450}  # the chart from October 2026


def month(year, m, size, income, kids, half):
    f = year if m >= 10 else year - 1; t = f - 2024; size = max(2, min(size, 8)); first, more = FPG[f]
    if income > (HALF if half else FULL)[size][t] + .005: return 0.0
    over = max(income - math.floor((first + more * (size - 1)) / 12 + .5), 0); level = min(1 + math.ceil(round(over / (NEW[size] if t == 2 else WIDTH[size][t > 0]), 9)), 28)
    fee = min(over * SHARE[level] * (1 + .5 * (kids > 1) + .25 * max(kids - 2, 0)), .07 * income); return max(COST * kids - fee, 0)


def law(people, year, new):
    care = [i for i, p in enumerate(people) if p["days"]]; parents = [i for i, p in enumerate(people) if set(p["kids"]) & set(care)]
    if not parents: return round(12.0 * COST * len(care), 2)               # a caregiver's income doesn't count
    family = set(parents) | set(care)
    for i in parents:
        family |= {k for k in people[i]["kids"] if people[k]["role"] == "D"}
        if people[i]["role"] != "D": family |= {j for j, q in enumerate(people) if q["role"] == "D" and q["unit"] == people[i]["unit"]}
    income = sum(people[i]["pay"] / 12 + people[i]["inst"] + (people[i]["win"] / 12 if people[i]["when"] == "in" else 0) for i in parents)
    return round(sum(month(year, m, len(family), income, len(care), new and year < 2026) for m in range(1, 13)), 2)


def due(people):
    """The part of the prizes that the law counts, a month: only that of a parent of a child in care."""
    care = {i for i, p in enumerate(people) if p["days"]}; return round(sum(p["inst"] + (p["win"] / 12 if p["when"] == "in" else 0) for p in people if set(p["kids"]) & care), 2)


def make(name, people, year, new=False, **k): return dict(name=name, people=people, new=new, law=law(people, year, new), due=due(people), **k)


def enter(people, mode):
    """Entries from the facts: ids are the places in the list, from 1; 99 is a parent elsewhere."""
    for i, p in enumerate(people):
        named = [j + 1 for j, q in enumerate(people) if i in q["kids"]][:2]
        if mode in ("ids", "ids and counts") and (named or p["age"] < 18): named += [99] * (2 - len(named)); p["p1"], p["p2"] = named
        if mode in ("counts", "ids and counts"): p["own"] = len(p["kids"])
        if mode == "is_parent" and p["kids"]: p["isp"] = True


def wage(r, low=20, high=62): return 600 * r.randint(int(low * 1000 / 600), int(high * 1000 / 600))


def prize(r, people, share=.65):
    adults = [p for p in people if p["age"] >= 18]
    if r.random() < share:
        w = r.choice(adults)
        if r.random() < .15: w["inst"] = r.choice([50, 100, 250, 400, 750])
        else: w.update(win=r.choice([600, 1200, 2400, 3000, 6000, 6000, 12000, 12000, 18000, 24000, 36000, 60000]), when=r.choices(["in", "out"], [.85, .15])[0])
    return next(({"H": "a filer wins", "S": "a filer wins", "D": "a dependent wins"}[p["role"]] for p in adults if p["win"] or p["inst"]), "no prize")


KINDS = {"one parent": 40, "couple on one return": 27, "unmarried parents on two returns": 11, "unmarried parents on one return": 4, "parent, grandparent apart": 5, "grandparent claims parent and child": 3, "grandparent claims the child, parent files": 2,
         "grandparent alone with grandchild": 2, "parent and partner without children": 3, "parent and partner with a child": 2, "parent and housemate": 1, "parent also raises a niece or nephew": 1, "parent and a younger brother or sister": 1}
GRAND = {"parent, grandparent apart": 30, "grandparent claims parent and child": 45, "grandparent claims the child, parent files": 25}
OTHER = {"parent and partner with a child": 30, "daughter of the parent has a child": 25, "grandparent alone with grandchild": 20, "parent also raises a niece or nephew": 15, "parent and a younger brother or sister": 10}


def home(r, kind):
    kid = r.randint(1, 4); more = [r.randint(1, 4)] * (r.random() < .2); sib = [r.randint(6, 16) for _ in range(r.choices([0, 1, 2], [.6, .3, .1])[0])]; age = r.randint(23, 44)
    if kind == "one parent": ps = [P(age, pay=wage(r))]; claim = "F"; par = [0]
    elif kind == "couple on one return": ps = [P(age, pay=wage(r), mar="c"), P(max(20, age + r.randint(-7, 7)), role="S", mar="c", pay=wage(r, 15, 45) if r.random() < .7 else 0)]; par = [0, 1]; claim = "F"
    elif kind == "unmarried parents on two returns": ps = [P(age, pay=wage(r)), P(max(20, age + r.randint(-7, 7)), "X", pay=wage(r, 15, 45))]; par = [0, 1]; claim = "F"
    elif kind == "unmarried parents on one return": ps = [P(age, pay=wage(r)), P(max(20, age + r.randint(-7, 7)), role="D", stu=True)]; par = [0, 1]; claim = "F"
    elif kind == "parent, grandparent apart": ps = [P(age, pay=wage(r)), P(age + r.randint(18, 34), "X", pay=wage(r) if r.random() < .6 else 0)]; par = [0]; claim = "F"
    elif kind == "grandparent claims parent and child": d = r.randint(18, 23); ps = [P(d + r.randint(17, 32), pay=wage(r)), P(d, role="D", stu=True)]; par = [1]; claim = "F"; kid = r.randint(1, max(1, min(4, d - 16))); more = []
    elif kind == "grandparent claims the child, parent files": d = r.randint(22, 34); ps = [P(d + r.randint(17, 32), pay=wage(r)), P(d, "X", pay=wage(r, 15, 35))]; par = [1]; claim = "F"
    elif kind == "grandparent alone with grandchild": ps = [P(r.randint(44, 72), pay=wage(r) if r.random() < .7 else 0)]; par = []; claim = "F"
    elif kind in ("parent and partner without children", "parent and partner with a child", "parent and housemate"): ps = [P(age, pay=wage(r)), P(max(20, age + r.randint(-9, 9)), "X", pay=wage(r) if r.random() < .8 else 0)]; par = [0]; claim = "F"
    elif kind == "parent and a younger brother or sister": age = r.randint(34, 44); ps = [P(age, pay=wage(r)), P(age - r.randint(12, 16), "X", pay=wage(r, 15, 40))]; par = [0]; claim = "F"
    elif kind == "parent also raises a niece or nephew": ps = [P(age, pay=wage(r))]; par = [0]; claim = "F"
    elif kind == "daughter of the parent has a child": d = r.randint(18, 21); ps = [P(d + r.randint(18, 24), pay=wage(r)), P(d, role="D", stu=True)]; par = [0]; claim = "F"
    kids = []
    def child(a, days, who, unit=claim): ps.append(K(a, unit, days)); i = len(ps) - 1; [ps[w].update(kids=ps[w]["kids"] + [i]) for w in who]; return i
    child(kid, 20, par); [child(a, 20, par) for a in more]
    young = min((ps[w]["age"] for w in par), default=40)
    for a in sib:
        if young - a >= 17: child(a, 0, par)
    if kind.startswith("parent, grandparent"): ps[1]["kids"] = [0]
    if kind.startswith("grandparent claims"):
        ps[0]["kids"] = [1]
        if r.random() < .3: child(r.randint(6, 17), 0, [0])
        if r.random() < .1: child(r.randint(1, 4), 20, [0])
        if r.random() < .15: ps.append(P(min(ps[0]["age"] - 17, ps[1]["age"] + r.randint(1, 6)), "Y", pay=wage(r))); ps[0]["kids"] = ps[0]["kids"] + [len(ps) - 1]
    if kind.startswith("grandparent alone") and ps[0]["age"] < 60 and r.random() < .35: child(r.randint(8, 17), 0, [0])
    if kind == "parent and partner with a child": child(r.randint(2, 15), 0, [1], "X")
    if kind.startswith("parent also"): child(r.randint(6, 16), 0, [])
    if kind.startswith("daughter"): child(r.randint(0, 2), 0 if r.random() < .6 else 20, [1]); ps[0]["kids"] = ps[0]["kids"] + [1]
    return ps


def draw(year, seed, n, kinds, name):
    r = random.Random(1145400 + seed + year); out = []
    for _ in range(n):
        kind = r.choices(list(kinds), list(kinds.values()))[0]; ps = home(r, kind); win = prize(r, ps)
        mode = r.choices(["counts", "ids and counts", "ids", "is_parent", "nothing"], [.5, .12, .08, .08, .22])[0]; enter(ps, mode)
        if mode == "counts" and kind.startswith("grandparent claims") and r.random() < .2: ps[1]["own"] = 0; mode = "counts, the child's parent left out"
        out.append(make(kind, ps, year, new=year == 2025 and r.random() < .15, set=name, mode=mode, win=win))
    return out


def fixed(year):
    """Homes with known amounts for 2026: main, 095419a2ac, the new commit."""
    out = []
    def h(name, ps, mode, *want): enter(ps, mode); out.append(make(name, ps, year, set="fixed", mode=mode, win="", want=want))
    A = lambda pay=48000, win=12000, age=35, **k: P(age, pay=pay, win=win, **k); a, b, c = 11048.72, 9254.59, 9254.59
    h("A: one parent, count 1, prize", [A(kids=[1]), K()], "counts", a, b, c)
    h("A with is_parent", [A(kids=[1]), K()], "is_parent", a, b, c); h("A, nothing entered", [A(kids=[1]), K()], "nothing", a, a, a)
    h("prize 600, 36,000", [A(36000, 600, kids=[1]), K()], "counts", 12279.75, 12242.25, 12242.25); h("prize 60,000", [A(win=60000, kids=[1]), K()], "counts", a, 0, 0); h("installments 250", [A(win=0, inst=250, kids=[1]), K()], "counts", a, 10673.46, 10673.46)
    h("couple 84,000, counts for both", [A(mar="c", kids=[2]), P(35, role="S", mar="c", pay=36000, kids=[2]), K()], "counts", 6795.84, 4206.60, 4206.60)
    h("unmarried parents, two returns, ids, second wins", [A(win=0, kids=[2]), P(35, "X", pay=36000, win=12000, kids=[2]), K()], "ids", 6795.84, 4206.60, 4206.60)
    h("limit 7,994 with 6,000", [A(89928, 6000, kids=[1]), K()], "counts", 3039.50, 1554.29, 1554.29); h("limit 7,994 with 6,000.12", [A(89928, 6000.12, kids=[1]), K()], "counts", 3039.50, 402.61, 402.61); h("limit 7,994 with 5,999.88", [A(89928, 5999.88, kids=[1]), K()], "counts")
    h("b1: grandparent wins, own child of 10 not in care, ids", [A(age=45, kids=[1, 2]), K(10, days=0), P(20, role="D", stu=True, kids=[3]), K()], "ids", 12363.31, 11348.19, 12363.31)
    h("b2: partner with a child of 9 not in care wins 60,000, ids", [A(win=0, kids=[1]), K(), P(30, "X", win=60000, kids=[3]), K(9, "X", 0)], "ids", 12363.31, 4047.68, 12363.31)
    h("b2 with one day of care for the child of 9", [A(win=0, kids=[1]), K(), P(30, "X", win=60000, kids=[3]), K(9, "X", 1)], "ids")
    D = lambda age=20, **k: P(age, role="D", stu=True, **k); g = (11780.94, 10529.01, 11780.94)
    h("c: grandparent wins, count 1 for both adults", [A(age=45, kids=[1]), D(kids=[2]), K()], "counts", *g)
    h("c: the young parent wins", [A(win=0, age=45, kids=[1]), D(win=12000, kids=[2]), K()], "counts", 11780.94, 10529.01, 10529.01)
    h("control: parent of 3 and 15, count 2", [A(age=40, kids=[1, 2]), K(), K(15, days=0)], "counts", 11780.94, 10529.01, 10529.01)
    h("unmarried parents on one return, count 1 each", [A(kids=[2]), D(33, kids=[2]), K()], "counts", 11780.94, 10529.01, 10529.01)
    for y in (31, 30, 29): h(f"count 1 for both adults, {45 - y} years apart", [A(age=45, kids=[1]), D(y, kids=[2]), K()], "counts", 11780.94, 10529.01, 10529.01 if y == 31 else 11780.94)
    h("grandparent of a teenager too, count 2", [A(age=48, kids=[1, 2]), K(15, days=0), D(kids=[3]), K()], "counts", 12363.31, 11348.19, 12363.31)
    h("grandparent claims the child, parent files", [A(age=60, kids=[1]), P(30, "X", kids=[2]), K()], "counts", *g)
    h("both generations with a child in care, count 2 and 1", [A(age=45, kids=[1, 2]), D(kids=[3]), K(4), K(3)], "counts")
    h("daughter wins, her baby not in care", [A(win=0, age=40, kids=[1, 2]), K(), D(19, win=12000, kids=[3]), K(1, days=0)], "counts", 12363.31, 11348.19, 12363.31)
    h("parent wins, daughter's baby not in care (twin)", [A(age=40, kids=[1, 2]), K(), D(19, kids=[3]), K(1, days=0)], "counts", 12363.31, 11348.19, 12363.31)
    h("parent wins, own mother apart", [A(kids=[1]), K(), P(60, "X", pay=30000, kids=[0])], "counts", 7755.16, 5555.22, 5555.22); h("the mother apart wins", [A(win=0, kids=[1]), K(), P(60, "X", pay=30000, win=12000, kids=[0])], "counts", 7755.16, 7755.16, 7755.16)
    h("grandparent count 1, parent enters nothing", [A(age=45, kids=[1]), D(kids=[]), K()], "counts", *g); out[-1].update(law=13200.0, due=0)
    h("grandparent alone with own child of 15 and grandchild", [A(age=50, kids=[1]), K(15, days=0), K()], "counts", *g)
    h("parent with a niece of 8 (twin)", [A(kids=[1]), K(), K(8, days=0)], "counts", *g)
    h("grandparent count 2: the parent and an uncle apart", [A(age=50, kids=[1, 3]), D(kids=[2]), K(), P(26, "X", pay=30000)], "counts", *g)
    h("parent whose brother of 20 files apart", [A(kids=[1]), K(), P(20, "X", pay=30000)], "counts", a, b, c)
    h("open: grandparent alone, count 1 by mistake", [A(age=50, kids=[]), K()], "counts", a, b, c); out[-1]["people"][0]["own"] = 1
    h("open: grandparent claims the child, parent apart enters nothing", [A(age=60, kids=[1]), P(30, "X", kids=[]), K()], "counts", a, b, c); out[-1].update(law=13200.0, due=0)
    return out


def homes(year): return draw(year, 0, 420, KINDS, "ordinary") + draw(year, 1, 130, GRAND, "three generations") + draw(year, 2, 90, OTHER, "other children") + fixed(year)


def entered(h):
    """The calculated variables that a home enters: homes with the same set share a simulation."""
    return "is_parent" if any(p["isp"] is not None for p in h["people"]) else "person_id" if any(p["p1"] or p["p2"] for p in h["people"]) else "none"


if __name__ == "__main__":
    import collections
    for y in (2025, 2026):
        H = homes(y); print(y, len(H), collections.Counter(h["set"] for h in H), collections.Counter(entered(h) for h in H), collections.Counter(h["win"] for h in H), "paid by law", sum(h["law"] > 0 for h in H))
    for h in fixed(2026): print(f"{h['name'][:66]:66} {h['want']} law {h['law']}")
