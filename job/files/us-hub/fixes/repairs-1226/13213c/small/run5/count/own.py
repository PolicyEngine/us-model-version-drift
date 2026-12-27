"""A second reader's own invented Arkansas homes, and TEA and SNAP worked out from the rules apart from the model. Kinds that the first count doesn't have."""
import math, random
from decimal import Decimal as D, ROUND_HALF_UP

R = random.Random(2712)
pick = lambda *a: R.choice(a)
chance = lambda x: R.random() < x
d = lambda x: D(str(x))
cent = lambda x: d(x).quantize(D("0.01"), ROUND_HALF_UP)
whole = lambda x: int(d(x).quantize(D("1"), ROUND_HALF_UP))

PAY = [0, 81, 162, 204, 247, 286, 331, 373, 415, 457]
# USDA tables, 48 states: maximum allotment, standard deduction by size, gross and net limits by size, asset limits (others, aged or disabled), smallest benefit
FY24 = dict(top=[0, 291, 535, 766, 973, 1155, 1386, 1532, 1751], std=[0, 198, 198, 198, 208, 244, 279, 279, 279], gross=[0, 1580, 2137, 2694, 3250, 3807, 4364, 4921, 5478], net=[0, 1215, 1644, 2072, 2500, 2929, 3357, 3785, 4214], res=(2750, 4250), low=23)
FY25 = dict(top=[0, 292, 536, 768, 975, 1158, 1390, 1536, 1756], std=[0, 204, 204, 204, 217, 254, 291, 291, 291], gross=[0, 1632, 2215, 2798, 3380, 3963, 4546, 5129, 5712], net=[0, 1255, 1704, 2152, 2600, 3049, 3497, 3945, 4394], res=(3000, 4500), low=23)


def families(f):
    """20 CAR § 502-402: children with the parents and stepparents in the home, or else with the relative who cares for them. A shared parent or a marriage joins them."""
    P, sets = f["people"], []
    spouse = {a: b for a, b in f["couples"]} | {b: a for a, b in f["couples"]}
    for i, p in enumerate(P):
        if p["age"] >= 18 or p["ssi"]: continue
        adults = set(p["parents"]) | {spouse[j] for j in p["parents"] if j in spouse}
        if not adults and p.get("care") is not None: adults = {p["care"]}
        if not adults: continue
        new = {i} | adults
        for s in [s for s in sets if s & new]: sets.remove(s); new |= s
        sets.append(new)
    return sets


def tea(f, m):
    """The grants of all families in one month, and who is in a unit with a grant."""
    P = f["people"]; w = [d(p["months"][m] if p.get("months") else p["wages"]) for p in P]; total, cash = 0, set(); support = [d(p["support"]) / 12 for p in P]
    for j, p in enumerate(P):  # support entered on an adult on SSI is the child's
        if p["ssi"] and p["age"] >= 18 and p["support"]:
            for i in p["support_for"]: support[i] += d(p["support"]) / 12 / len(p["support_for"])
            support[j] = D(0)
    kept = d("0.32") if f.get("enrolled") else d("0.8")
    for s in families(f):
        kids = [i for i in s if P[i]["age"] < 18 and not P[i]["ssi"]]; adults = [i for i in s if P[i]["age"] >= 18 and not P[i]["ssi"]]; unit = kids + adults
        earned = sum((w[i] for i in adults), D(0)); income = cent(earned * kept + sum((support[i] for i in unit), D(0)))
        if income > 513 or sum((cent(P[i]["assets"]) for i in unit), D(0)) > 3000: continue
        g = PAY[min(len(unit), 9)]
        if cent(earned) >= 1026: g = whole(d(g) / 2)
        total += g; cash |= set(unit)
    return total, cash


def snap(f, m, grant):
    P = f["people"]; T = FY25 if m >= 9 else FY24; n = len(P); total, cash = grant
    w = [d(0) if p["age"] < 18 and p.get("k12", True) else d(p["months"][m] if p.get("months") else p["wages"]) for p in P]
    earned = sum(w, D(0)); gross = earned + sum((d(p["support"]) / 12 for p in P), D(0)) + total
    net = max(whole(gross - earned * d("0.2") - T["std"][n]), 0); sick = any(p["ssi"] for p in P)
    savings = sum((d(p["assets"]) for i, p in enumerate(P) if not p["ssi"] and i not in cash), D(0))
    passes = net <= T["net"][n] and (sick or gross <= T["gross"][n]) and savings <= T["res"][sick]
    if not (passes or all(p["ssi"] or i in cash for i, p in enumerate(P))): return 0
    return max(T["top"][n] - math.ceil(cent(net * d("0.3"))), T["low"] if n <= 2 else 0)


def law(f):
    a = [tea(f, m) for m in range(12)]; return [x for x, _ in a], [snap(f, m, a[m]) for m in range(12)]


WAGES = [0, 0, 0, 0, 300, 400, 641.25, 641.26, 900, 1100, 1300, 1600, 2000, 2600]
SAVINGS = [0, 0, 0, 0, 600, 1500, 2700, 2800, 2900, 3000, 3000.01, 5000]


class Home:
    def __init__(s, kind): s.f = dict(kind=kind, year=2024, people=[], taxes={}, marital=[], couples=[], by_month=False); s.far = 90
    def add(s, age, ret, **k):
        P = s.f["people"]; P.append({**dict(age=min(age, 64), id1=0, id2=0, own=0, ssi=False, support=0, wages=0, assets=0, cofa=False, dep=False, parents=[]), **k}); i = len(P) - 1
        s.f["taxes"].setdefault(ret, []).append(i); s.f["marital"].append([i]); return i
    def wed(s, a, b): s.f["marital"] = [m for m in s.f["marital"] if m not in ([a], [b])] + [[a, b]]; s.f["couples"].append((a, b))
    def ids(s, i, mode):
        p = s.f["people"][i]; own = [j + 1 for j in p["parents"]]
        while len(own) < 2: s.far += 1; own.append(s.far)
        p["id1"], p["id2"] = dict(both=(own[0], own[1]), one=(own[0], 0), swap=(0, own[0]), other=(own[1], 0), none=(0, 0))[mode]
    def end(s, share=.85, extra=None):
        P = s.f["people"]
        for j, p in enumerate(P):
            n = sum(j in q["parents"] for q in P); p["own"] = n if n and chance(share) else 0
        if chance(.2):
            who = [i for i, p in enumerate(P) if p["age"] >= 18 and not p["ssi"]]
            if who:
                s.f["by_month"] = True; w = pick(*who); a, b, c = R.choice(WAGES), R.choice(WAGES), R.randint(1, 11)
                for p in P: p["months"] = [p["wages"]] * 12
                P[w]["months"] = [a] * c + [b] * (12 - c); s.f["kind"] += ", by month"
        s.f["taxes"] = list(s.f["taxes"].values()); s.f["couples"] = [list(c) for c in s.f["couples"]]; return s.f


def minor_files_alone():
    """A minor of 15 to 17 with an own return: the mother's child, or somebody whose parents live elsewhere and for whom nobody in the home is responsible."""
    son = chance(.6); h = Home("a minor files alone: " + ("own child" if son else "nobody's child")); a = R.randint(34, 52)
    M = h.add(a, "m", wages=pick(0, 0, 400, 900), assets=pick(0, 0, 0, 1000)); k = h.add(R.randint(1, 14), "m", parents=[M]); h.ids(k, pick("one", "one", "both", "none"))
    school = chance(.6); S = h.add(R.randint(15, 17), "s", parents=[M] if son else [], wages=0 if school else pick(0, 800, 2000, 2700), k12=school, assets=pick(0, 0, 1000, 2000, 2800, 2900)); mode = pick("none", "none", "one", "other", "both") if son else pick("none", "none", "one", "both"); h.ids(S, mode)
    h.f["kind"] += f", ids {mode}"; f = h.end(pick(.0, 1)); f["kind"] += ", counts entered" if f["people"][M]["own"] else ", no counts"; return f


def married_second_family():
    who = pick("daughter", "brother", "friend"); h = Home(f"second family with a married couple: {who}"); b = R.randint(19, 34); a = b + R.randint(17, 28) if who == "daughter" else R.randint(24, 50)
    A = h.add(a, "a", wages=pick(0, 0, 400, 900), assets=R.choice(SAVINGS)); k = h.add(R.randint(0, min(17, a - 16)), "a", parents=[A]); h.ids(k, pick("one", "one", "both", "none"))
    B = h.add(b, "b", parents=[A] if who == "daughter" else [], wages=R.choice(WAGES), assets=pick(0, 0, 1500)); H = h.add(max(19, b + R.randint(-5, 9)), "b", wages=R.choice(WAGES), assets=pick(0, 0, 1500)); h.wed(B, H)
    if who == "daughter": h.ids(B, pick("one", "both", "none"))
    kid = h.add(R.randint(0, max(0, min(17, min(h.f["people"][B]["age"], h.f["people"][H]["age"]) - 16))), pick("b", "b", "b", "a") if who == "daughter" else "b", parents=[B, H] if chance(.7) else [B]); h.ids(kid, pick("one", "both", "none", "other"))
    return h.end()


def caretaker_with_own_child():
    h = Home("an own child and a child in care"); a = R.randint(38, 62); G = h.add(a, "g", wages=pick(0, 0, 300, 641.25, 1100), assets=R.choice(SAVINGS))
    k = h.add(R.randint(max(1, a - 45), min(17, a - 17)), "g", parents=[G]); h.ids(k, pick("one", "both", "none"))
    for _ in range(pick(1, 1, 2)): c = h.add(R.randint(0, min(17, a - 32)), "g", care=G); h.ids(c, "both")
    if chance(.35): H = h.add(max(30, a + R.randint(-8, 8)), "g", wages=pick(0, 0, 900, 2000), assets=pick(0, 0, 2000)); h.wed(G, H); h.f["kind"] += ", husband"
    if chance(.5): S = h.add(R.randint(18, max(18, a - 18)), "s", parents=[G], wages=pick(0, 0, 1000, 2600), assets=pick(0, 0, 2900, 5000)); h.ids(S, pick("one", "both", "none")); h.f["kind"] += ", grown child"
    return h.end()


def yours_mine_ours():
    h = Home("partners with a child in common"); a = R.randint(24, 46); b = max(20, a + R.randint(-9, 9)); M = h.add(a, "m", wages=pick(0, 0, 400, 641.25), assets=pick(0, 0, 1000, 2900)); X = h.add(b, "x", wages=R.choice(WAGES), assets=R.choice(SAVINGS))
    both = h.add(R.randint(0, max(0, min(17, min(a, b) - 17))), pick("m", "m", "x"), parents=[M, X]); h.ids(both, pick("one", "both", "swap", "other"))
    if chance(.6): c = h.add(R.randint(0, max(0, min(17, a - 16))), "m", parents=[M], ssi=chance(.15)); h.ids(c, pick("one", "both", "swap")); h.f["kind"] += ", her child"
    if chance(.6): c = h.add(R.randint(0, max(0, min(17, b - 16))), pick("x", "x", "m"), parents=[X], ssi=chance(.2)); h.ids(c, pick("one", "both", "other", "none")); h.f["kind"] += ", his child"
    return h.end(.95)


def teen_parent():
    h = Home("a minor mother"); t = R.randint(15, 17); a = t + R.randint(16, 30); G = h.add(a, "g", wages=pick(0, 0, 400, 641.25, 1300), assets=R.choice(SAVINGS)); T = h.add(t, "g", parents=[G]); h.ids(T, pick("one", "both", "none"))
    B = h.add(R.randint(0, 1), "g", parents=[T]); h.ids(B, pick("one", "both", "one"))
    if chance(.4): c = h.add(R.randint(2, 13), "g", parents=[G]); h.ids(c, pick("one", "both"))
    what = pick(None, "father", "uncle", "partner")
    if what == "father": X = h.add(R.randint(18, 21), "x", wages=pick(0, 0, 641.25, 1300), assets=pick(0, 0, 2900)); h.f["people"][B]["parents"] = [T, X]; h.ids(B, pick("one", "one", "both"))
    if what == "uncle": U = h.add(R.randint(18, 24), "x", parents=[G] if a > 41 else [], wages=pick(0, 0, 1300, 2600), assets=pick(0, 0, 2900)); a > 41 and h.ids(U, pick("one", "both"))
    if what == "partner": h.add(max(24, a + R.randint(-8, 8)), "x", wages=pick(0, 0, 1300, 2600), assets=pick(0, 0, 2900))
    h.f["kind"] += f", {what}" if what else ""; return h.end()


def on_tea_already():
    h = Home("on TEA already"); h.f["enrolled"] = True; a = R.randint(24, 46); b = max(20, a + R.randint(-9, 6)); on_ssi = chance(.5)
    M = h.add(a, "m", ssi=on_ssi, wages=0 if on_ssi else pick(0, 0, 400), support=pick(1200, 4800, 6156, 6168, 7200, 9600) if on_ssi else 0); X = h.add(b, "x", wages=pick(0, 0, 641.25, 1025.99, 1026, 1300, 1603, 1604, 2000), assets=pick(0, 0, 1000, 2900, 3000, 3000.01))
    c = [h.add(R.randint(0, max(0, min(17, min(a, b) - 17))), "m", parents=[M, X])]; h.ids(c[0], pick("one", "both"))
    if chance(.5): c.append(h.add(R.randint(0, max(0, min(17, a - 17))), "m", parents=[M], ssi=on_ssi and chance(.5))); h.ids(c[-1], pick("one", "both", "none"))
    if on_ssi: h.f["people"][M]["support_for"] = pick(c, c[:1], c[-1:]); h.f["kind"] += ", parent on SSI with support"
    return h.end(.95)


def two_who_report():
    """The child's second parent and an uncle, sister or friend with a child of their own who isn't in a TEA unit: grown or on SSI."""
    h = Home("a second parent and somebody else who reports a child"); a = R.randint(24, 44); b = max(20, a + R.randint(-9, 5)); M = h.add(a, "m", wages=pick(0, 0, 400), assets=pick(0, 0, 1000)); X = h.add(b, "x", wages=R.choice(WAGES), assets=R.choice(SAVINGS)); there = chance(.7)
    k = h.add(R.randint(0, max(0, min(17, min(a, b) - 17))), "m", parents=[M, X] if there else [M]); h.ids(k, pick("one", "one", "both"))
    if not there: h.f["kind"] = "a partner who reports no child, and somebody else who reports one"
    u = R.randint(36, 60); U = h.add(u, "u", wages=pick(0, 0, 1300, 2600), assets=pick(0, 0, 2900)); grown = chance(.5)
    c = h.add(R.randint(18, u - 17) if grown else R.randint(1, 17), pick("u", "u", "m"), parents=[U], ssi=not grown, dep=True); h.ids(c, pick("one", "other", "none", "both")); h.f["people"][c]["dep"] = grown
    if chance(.4): h.f["people"][M]["id1"] = h.f["people"][U]["id1"] = 77
    return h.end(.95)


def father_on_ssi():
    h = Home("a second parent on SSI with support"); a = R.randint(30, 48); b = max(28, a + R.randint(-9, 5)); M = h.add(a, "m", wages=pick(0, 0, 400, 641.25), assets=pick(0, 0, 1000)); X = h.add(b, "x", ssi=True, support=pick(1200, 4800, 6156, 6168, 9600), assets=pick(0, 0, 2900))
    k = h.add(R.randint(0, max(0, min(17, min(a, b) - 17))), "m", parents=[M, X]); h.ids(k, pick("one", "one", "both")); old = b >= 36 and chance(.35)
    t = h.add(R.randint(18, 19) if old else R.randint(1, max(1, min(17, b - 17))), pick("x", "x", "m"), parents=[X], ssi=not old and chance(.3)); h.ids(t, pick("one", "both", "other", "none")); h.f["people"][X]["support_for"] = [t]
    return h.end(.95)


def one_return():
    h = Home("both parents on one return"); a = R.randint(22, 46); b = max(20, a + R.randint(-9, 9)); M = h.add(a, "m", wages=pick(0, 0, 400), assets=pick(0, 0, 1000)); X = h.add(b, "m", wages=R.choice(WAGES), assets=R.choice(SAVINGS), dep=chance(.5)); father = chance(.7)
    k = h.add(R.randint(0, max(0, min(17, min(a, b) - 17))), "m", parents=[M, X] if father else [M]); h.ids(k, pick("one", "both", "none"))
    if not father: h.f["kind"] = "an uncle on the mother's return"; h.f["people"][X]["dep"] = True
    if chance(.4): S = h.add(R.randint(18, 24) if a > 41 else 18, "m" if chance(.5) else "s", parents=[M] if a > 35 else [], wages=pick(0, 0, 900), assets=pick(0, 0, 2900), dep=True); a > 35 and h.ids(S, pick("one", "both")); h.f["kind"] += ", grown child"
    return h.end(.95)


KINDS = [(minor_files_alone, 700), (married_second_family, 600), (caretaker_with_own_child, 600), (yours_mine_ours, 700), (teen_parent, 600), (on_tea_already, 600), (two_who_report, 700), (father_on_ssi, 500), (one_return, 500)]


def homes():
    out = []
    for make, n in KINDS:
        for _ in range(n):
            f = make(); f["maker"] = make.__name__; k = len(f["people"]); assert sorted(i for t in f["taxes"] for i in t) == list(range(k)) == sorted(i for t in f["marital"] for i in t), f
            if k <= 8: out.append(f)
    return out
