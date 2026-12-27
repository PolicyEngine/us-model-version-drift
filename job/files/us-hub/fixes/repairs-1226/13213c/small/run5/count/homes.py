"""Made-up Arkansas homes for the count, with the lawful amounts worked out apart from the model.

The first 10,000 families are drawn as before by gen.py and gen2.py. The other kinds are new. 20 CAR § 502-402(f)(3)(A) keeps two
families in one house apart, so ``law`` gives each family its own unit and grant.
"""
import copy, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import gen, gen2
from gen import C

R = random.Random(12261393)
person = gen.person


# ---- the rules, one unit for each family ------------------------------------------------------------------------
def groups(f):
    """Separate families: a child with its parents and stepparents; a shared parent, a married couple or a caretaker joins them."""
    P, out = f["people"], []

    def join(g):
        for h in [h for h in out if h & g]:
            out.remove(h); g |= h
        out.append(g)

    for i, p in enumerate(P):
        if p["age"] < 18 and not p["ssi"]:
            if p["parents"] or p["step"]: join({i, *p["parents"], *p["step"]})
            else:
                care = [j for j, q in enumerate(P) if q["relative"]]
                if care: join({i, care[0]})
    for pair in f.get("couples", []):
        if sum(bool(h & set(pair)) for h in out) > 1: join(set(pair))
    return out


def with_support_on_children(f):
    """Support that a parent on SSI receives, put on the children whom it is for: ``support_for``, or equal parts."""
    g = copy.deepcopy(f); P = g["people"]
    for j, p in enumerate(P):
        if (p["ssi"] or p.get("prot")) and p["age"] >= 18 and p["support"]:
            whose = p.get("support_for")
            if whose is None: whose = [i for i, q in enumerate(P) if q["age"] < 18 and j in q["parents"]] or [i for i, q in enumerate(P) if q["age"] < 18 and j in q["step"]]
            if not whose: continue
            for i in whose: P[i]["support"] = P[i]["support"] + p["support"] / len(whose)
            p["support"] = 0
    return g


def tea(f, year, m):
    """The grants of all families in the home, and who is in a unit that has one."""
    parts = groups(f)
    if len(parts) < 2 and not f.get("new"): return gen2.tea(f, year, m)
    whole = with_support_on_children(gen2.at(f, m)); total, cash = 0, set()
    for h in parts:
        idx = sorted(h); pos = {j: k for k, j in enumerate(idx)}; sub = copy.deepcopy(whole)
        sub["people"] = [sub["people"][j] for j in idx]
        for p in sub["people"]:
            p["parents"] = [pos[j] for j in p["parents"] if j in pos]; p["step"] = [pos[j] for j in p["step"] if j in pos]
        grant, unit = gen.tea(sub, year, m)
        total += grant; cash |= {idx[k] for k in unit} if grant else set()
    return total, cash


def law(f, compact_in_snap=False):
    """TEA and SNAP for the twelve months. SNAP leaves out the wages of a child who goes to school (7 CFR 273.9(c)(7)).

    With ``compact_in_snap`` residents from the Compact states are SNAP members from March 2024 (8 U.S.C. 1612(a)(2)(N)); the model leaves them out, as on main."""
    year, months, out = f["year"], f.get("by_month"), []
    for m in range(1, 13):
        if m not in (1, 10) and not months and (m > 3 or not any(p["cofa"] for p in f["people"])):
            out.append(out[-1]); continue
        grant = tea(f, year, m); g = gen2.at(f, m)
        for p in g["people"]:
            if p["age"] < 18 and p.get("k12", True): p["wages"] = 0
            if compact_in_snap and (year, m) >= (2024, 3): p["cofa"] = False
        out.append((grant[0], gen.snap(g, year if m < 10 else f"{year} from October", m, {k: grant for k in range(1, 13)})))
    return [x for x, _ in out], [y for _, y in out]


# ---- the first 10,000 families ----------------------------------------------------------------------------------
def first():
    gen.R.seed(11393); fams = []
    for year, number in ((2024, 5000), (2022, 1000)):
        makers = [k for k, w in gen.KINDS for _ in range(w) if year == 2024 or k is not gen.compact]
        for _ in range(number):
            f = gen.R.choice(makers)(); f["year"] = year; fams.append(f)
    gen.R.seed(13213)
    pool = [k for k, w in gen2.KINDS for _ in range(w)]
    for number, by_month, year in ((2500, False, 2024), (500, False, 2022), (1000, True, 2024)):
        for _ in range(number):
            f = (gen2.months if by_month else gen.R.choice(pool))(); f["year"] = year; f["by_month"] = by_month
            if year == 2022:
                for p in f["people"]: p["cofa"] = False
            fams.append(f)
    return fams


# ---- new kinds ---------------------------------------------------------------------------------------------------
WAGES = [0, 0, 0, 0, 300, 400, 641.25, 641.26, 900, 1000, 1300, 1500, 1800, 2000, 2500, 2900]
SAVINGS = [0, 0, 0, 0, 0, 1000, 2500, 2749, 2750, 2750.01, 2900, 3000, 3000.01, 3500, 17000]
SUPPORT = [1200, 2676, 2688, 3600, 4800, 6156, 6168, 7200, 9600, 12312, 12336]
pick = lambda *a: R.choice(a)
chance = lambda x: R.random() < x


class Home:
    def __init__(s, kind, year=2024):
        s.kind, s.year, s.people, s.returns, s.marital, s.couples, s.absent, s.by_month = kind, year, [], {}, [], [], 90, False

    def add(s, age, ret, **k):
        s.people.append(person(age, **k)); i = len(s.people) - 1
        s.returns.setdefault(ret, []).append(i); s.marital.append([i]); return i

    def marry(s, a, b):
        s.marital = [m for m in s.marital if m not in ([a], [b])] + [[a, b]]; s.couples.append([a, b])

    def away(s):
        s.absent += 1; return s.absent

    def ids(s, i, mode, absent=None):
        """both, one (the first parent), other (only the second one), swap (one, in the second place), none."""
        p = s.people[i]; own = [j + 1 for j in p["parents"]]; full = (own + [absent or s.away(), s.away()])[:2]
        p["id1"], p["id2"] = {"both": tuple(full), "one": (full[0], 0), "other": (full[1], 0), "swap": (0, full[0]), "none": (0, 0)}[mode]

    def count(s, share):
        for j, p in enumerate(s.people):
            n = sum(j in q["parents"] or j in q.get("counted_by", []) for q in s.people); p["own"] = n if n and chance(share) else 0

    def months(s, who, a, b, change):
        s.by_month = True
        for i, p in enumerate(s.people): p.setdefault("months", [p["wages"]] * 12)
        s.people[who]["months"] = [a] * change + [b] * (12 - change)

    def done(s):
        f = dict(kind=s.kind, people=s.people, taxes=list(s.returns.values()), marital=s.marital, couples=s.couples, year=s.year, by_month=s.by_month, new=True)
        n = len(s.people); assert sorted(i for t in f["taxes"] for i in t) == list(range(n)) == sorted(i for t in f["marital"] for i in t), f
        return f


def two_families():
    """A parent with children, and somebody else in the home with children: a grown daughter, a sister, a friend or a partner."""
    year = pick(2024, 2024, 2024, 2022); other = pick("grown daughter", "grown daughter", "sister", "friend", "partner")
    h = Home(f"two families, {other}", year)
    b = R.randint(18, 34) if other == "grown daughter" else R.randint(20, 44); a = b + R.randint(16, 30) if other == "grown daughter" else R.randint(24, 50)
    A = h.add(a, "a", wages=pick(0, 0, 0, 300, 400, 900, 1500), assets=R.choice(SAVINGS)); m1 = pick("both", "one", "one", "swap", "none")
    for _ in range(pick(1, 1, 2)): k = h.add(R.randint(1, min(17, a - 15)), "a", parents=[A]); h.ids(k, m1)
    back = "a" if other == "grown daughter" and chance(.3) else "b"
    if other == "grown daughter":
        B = h.add(b, "b", parents=[A], wages=R.choice(WAGES), assets=pick(0, 0, 0, 1000, 2000)); h.ids(B, pick("one", "one", "both", "none"))
    else: B = h.add(b, "b", wages=R.choice(WAGES), assets=pick(0, 0, 0, 1000, 2000))
    if other == "sister" and chance(.6): h.people[A]["id1"] = h.people[B]["id1"] = 88
    m2 = pick("both", "one", "one", "other", "other", "none")
    for _ in range(pick(1, 1, 1, 2)): k = h.add(R.randint(0, max(0, min(14, b - 16))), back, parents=[B], cofa=year == 2024 and chance(.12)); h.ids(k, m2)
    if any(p["cofa"] for p in h.people) and chance(.5): h.people[B]["cofa"] = True
    if chance(.3):  # the other parent of the first or the second children lives there too
        of = pick(A, B); age = max(19, h.people[of]["age"] + R.randint(-8, 8)); kids = [i for i, q in enumerate(h.people) if q["parents"] == [of] and q["age"] < 18]
        X = h.add(age, "x", wages=R.choice(WAGES), assets=pick(0, 0, 2900)); h.kind += ", and a second parent"
        for i in kids:
            if h.people[i]["age"] <= age - 16: h.people[i]["parents"] = [of, X]; h.ids(i, pick("one", "one", "both"))
    if chance(.15):
        S = h.add(R.randint(18, 27) if a >= 45 else 18, "s", parents=[A] if a >= 45 else [], wages=pick(0, 0, 1000, 3000), assets=pick(0, 2900, 17000)); h.kind += ", and a grown sibling"
        if a >= 45: h.ids(S, "one")
    if chance(.12):
        h.people[A].update(ssi=True, wages=0, support=R.choice(SUPPORT)); h.people[A]["support_for"] = [i for i, q in enumerate(h.people) if A in q["parents"] and q["age"] < 18]
        h.kind += ", support on a parent on SSI"
    if chance(.06):
        kid = next(i for i, q in enumerate(h.people) if q["parents"][:1] == [A] and q["age"] < 18)
        if 2 * h.people[kid]["age"] <= a: h.marital = [m for m in h.marital if m not in ([A], [kid])] + [[A, kid]]; h.kind += ", one marital unit of parent and child"
    h.count(.75)
    if year == 2024 and chance(.35):
        who = B if chance(.7) else A
        if not h.people[who]["ssi"]: h.months(who, R.choice(WAGES), R.choice(WAGES), R.randint(1, 11)); h.kind += ", by month"
    return h.done()


def support_18():
    """A parent on SSI with support, a child in the unit, and others whom the support can be for."""
    year = pick(2024, 2022); a = R.randint(37, 56); h = Home("support on a parent on SSI", year)
    S = h.add(a, "a", ssi=True, support=R.choice(SUPPORT)); kids = [h.add(R.randint(2, 16), "a", parents=[S])]
    what = pick("son of 18 or 19", "son of 18 or 19", "child on SSI", "both", "another child"); h.kind += ", " + what
    if what in ("son of 18 or 19", "both"):
        own_return = chance(.5); k = h.add(pick(18, 19), "s" if own_return else "a", parents=[S], wages=pick(0, 0, 500)); kids.append(k)
        h.people[k]["dep"] = not own_return and chance(.6)
    if what in ("child on SSI", "both"): kids.append(h.add(R.randint(1, 16), "a", parents=[S], ssi=True))
    if what == "another child": kids.append(h.add(R.randint(1, 16), "a", parents=[S]))
    same = pick("one", "both", None, None)
    for k in kids: h.ids(k, same or pick("one", "both", "other", "none"))
    other = pick(None, None, "husband", "partner")
    if other:
        X = h.add(max(30, a + R.randint(-7, 7)), "a" if other == "husband" else "x", wages=pick(0, 0, 400, 641.25, 1500)); h.kind += ", " + other
        h.people[kids[0]]["parents"] = [S, X]; h.ids(kids[0], pick("one", "both", "both"))
        if other == "husband":
            h.marry(S, X)
            for k in kids[1:]: h.people[k]["step"] = [X]
    inside = [k for k in kids if h.people[k]["age"] < 18 and not h.people[k]["ssi"]]; outside = [k for k in kids if k not in inside]
    h.people[S]["support_for"] = pick(kids, inside, outside or inside)
    if chance(.15):
        for k in h.people[S]["support_for"]: h.people[k]["support"] = h.people[S]["support"] / len(h.people[S]["support_for"])
        h.people[S]["support"] = 0; h.kind += ", entered on each child"
    h.count(pick(0, .5, 1)); return h.done()


def stepfathers():
    """A mother and child with the husband or wife of the mother's parent, who reports her; and an uncle with a stepson."""
    year = pick(2024, 2024, 2022)
    if chance(.65):
        m = R.randint(18, 40); w = m + R.randint(15, 35); x = max(20, w + R.randint(-20, 12)); h = Home("grandparent and the grandparent's spouse", year)
        M = h.add(m, "m", wages=pick(0, 0, 400)); K = h.add(R.randint(0, max(0, min(17, m - 16))), "m", parents=[M]); h.ids(K, pick("one", "one", "both"))
        there = chance(.7)
        if there:
            W = h.add(w, "w", wages=pick(0, 0, 900)); X = h.add(x, "w", wages=R.choice(WAGES), assets=R.choice(SAVINGS)); h.marry(W, X)
            h.people[M]["parents"] = [W]; h.ids(M, pick("one", "both", "swap", "none", "other")); h.people[W]["own"] = 1
        else:
            X = h.add(x, "w", wages=R.choice(WAGES), assets=R.choice(SAVINGS)); h.ids(M, pick("both", "both", "one", "none")); h.kind = "stepparent of the mother, alone"
        h.people[X]["own"] = 1; h.people[M]["own"] = pick(0, 1); return h.done()
    u = R.randint(28, 50); h = Home("uncle with a stepson", year); m = R.randint(20, 44)
    M = h.add(m, "m", wages=pick(0, 0, 400)); K = h.add(R.randint(0, max(0, min(17, m - 16))), "m", parents=[M]); h.ids(K, pick("one", "one", "both"))
    U = h.add(u, "u", wages=R.choice(WAGES), assets=R.choice(SAVINGS)); s = R.randint(18, 26); h.people[U]["own"] = 1
    if chance(.75):
        V = h.add(max(s + 16, u + R.randint(-6, 8)), "u"); h.marry(U, V); s_ = h.add(s, "s", parents=[V]); h.ids(s_, pick("one", "both", "both", "none")); h.people[V]["own"] = 1
    else: s_ = h.add(min(s, u - 2), "s"); h.ids(s_, pick("both", "both", "one", "none")); h.kind += ", alone"
    if chance(.5): h.people[M]["id1"], h.people[M]["id2"] = pick((97, 98), (97, 0))
    h.people[M]["own"] = pick(0, 1); return h.done()


def second_parent_ids():
    """A second parent whom the child's one id leaves out, beside a mother with two ids, one or none."""
    year = pick(2024, 2024, 2022); m = R.randint(18, 44); r = max(18, m + R.randint(-9, 14)); h = Home("second parent" + (", older" if r > m else ", not older") + " than the mother", year)
    M = h.add(m, "m", wages=pick(0, 0, 400), assets=pick(0, 0, 1000)); X = h.add(r, "x", wages=R.choice(WAGES), assets=R.choice(SAVINGS))
    for _ in range(pick(1, 1, 2)): k = h.add(R.randint(0, max(0, min(17, min(m, r) - 14))), "m", parents=[M, X]); h.ids(k, pick("one", "one", "swap", "both"))
    h.ids(M, pick("both", "one", "none")); h.count(.85); return h.done()


def man_and_working_child():
    """SNAP beside a man who may be the father, with a child who works or a child less than 12 years younger."""
    young = chance(.35); father = chance(.5); m = R.randint(34, 52); h = Home(("father" if father else "uncle") + (" less than 12 years older than the child" if young else " and a child of 15 to 17 with wages"))
    if young: m = R.randint(22, 34); r = R.randint(20, 27); k_age = r - R.randint(8, 11) if father else R.randint(8, min(15, r - 1)); k_age = min(k_age, m - 12, 17)
    else: k_age = R.randint(15, 17); r = R.randint(32, 60)
    M = h.add(m, "m", assets=pick(0, 0, 500)); X = h.add(r, "x", wages=pick(0, 0, 0, 400, 1500, 2700), assets=R.choice(SAVINGS))
    K = h.add(k_age, "m", parents=[M, X] if father else [M], wages=0 if young else pick(500, 1500, 2200, 2694, 2695, 3000, 3500), k12=young or chance(.3))
    h.ids(K, pick("one", "one", "one", "both"))
    if chance(.3): k = h.add(R.randint(1, max(1, min(14, k_age))), "m", parents=[M]); h.ids(k, "both")
    if father and (young or chance(.4)): h.people[X]["own"] = 1
    h.people[M]["own"] = pick(0, sum(M in q["parents"] for q in h.people)); return h.done()


def dependent_of_19():
    """A second parent, and somebody of 19 to 22 on the return of either parent who is entered as a dependent or not."""
    m = R.randint(37, 55); r = R.randint(37, m) if chance(.8) else m + R.randint(1, 8); h = Home("a grown dependent beside a second parent", pick(2024, 2024, 2022)); side = pick("m", "x")
    M = h.add(m, "m", wages=pick(0, 0, 400), assets=pick(0, 0, 2900)); X = h.add(r, "x", wages=R.choice(WAGES), assets=pick(0, 0, 0, 2900))
    k = h.add(R.randint(1, 16), "m", parents=[M, X]); h.ids(k, pick("one", "one", "both")); G = M if side == "m" else X
    d = h.add(R.randint(19, 21), side, parents=[G], wages=pick(0, 0, 500, 1500), assets=pick(0, 0, 2900)); h.ids(d, pick("none", "none", "one", "other")); h.people[d]["dep"] = chance(.4)
    h.kind += " on the " + ("first" if side == "m" else "second") + " parent's return" + ("" if h.people[d]["dep"] else ", not entered as one"); h.count(pick(.6, 1))
    if h.year == 2024 and chance(.3): h.months(pick(M, X), R.choice(WAGES), R.choice(WAGES), R.randint(1, 11)); h.kind += ", by month"
    return h.done()


# Census Bureau, America's Families and Living Arrangements 2023. Table UC3, unmarried couples with biological children (male minus
# female): thousands. Table FG3, married couples (husband minus wife): thousands. Ages are even within a group.
UC3 = [((10, 20), 315), ((6, 9), 434), ((4, 5), 315), ((2, 3), 504), ((-1, 1), 893), ((-3, -2), 240), ((-5, -4), 95), ((-9, -6), 123), ((-20, -10), 91)]
FG3 = [((20, 35), 566), ((15, 19), 834), ((10, 14), 2927), ((6, 9), 7138), ((4, 5), 7793), ((2, 3), 12789), ((-1, 1), 22640), ((-3, -2), 4477), ((-5, -4), 2135), ((-9, -6), 1576), ((-14, -10), 604), ((-19, -15), 211), ((-35, -20), 180)]


def gap(table):
    (low, high), = R.choices([g for g, _ in table], [n for _, n in table]); return R.randint(low, high)


def by_age_gap(step):
    """As many second parents as stepparents of the mother, with the age gaps of couples in the Census tables. The mother has no ids or one that names somebody elsewhere."""
    while True:
        m = R.randint(18, 44)
        if step:  # the mother's parent was 15 to 40 at her birth, and doesn't live there any more
            parent = m + R.randint(15, 40); g = gap(FG3); r = parent - g if chance(.5) else parent + g
        else: r = m + gap(UC3)
        if 18 <= r <= 85 and (step or min(m, r) >= 16): break
    h = Home(("stepparent of the mother" if step else "second parent") + (", older than she is" if r > m else ", not older than she is"))
    M = h.add(m, "m"); X = h.add(min(r, 64), "x", wages=R.choice(WAGES))
    k = h.add(R.randint(0, max(0, min(17, m - 16, 17 if step else r - 16))), "m", parents=[M] if step else [M, X]); h.ids(k, "one")
    if chance(.5): h.ids(M, "one")
    h.people[X]["own"] = 1; h.people[M]["own"] = pick(0, 1); return h.done()


def support_by_month():
    """Support on a parent whose own income doesn't count, a partner whose wages change during the year, and others in the home."""
    a = R.randint(28, 52); h = Home("support by month", pick(2024, 2024, 2024, 2022)); prot = chance(.3); limit = 513 if h.year == 2024 else 223
    S = h.add(a, "a", support=R.choice(SUPPORT)); h.people[S].update({"prot": True} if prot else {"ssi": True}); h.kind += ", protected status" if prot else ", SSI"
    X = h.add(max(18, a + R.randint(-9, 6)), "x"); kids = [h.add(R.randint(0, max(0, min(17, a - 16, h.people[X]["age"] - 14))), "a", parents=[S, X])]; h.ids(kids[0], pick("one", "one", "one", "both"))
    if chance(.6): k = h.add(R.randint(0, min(17, a - 16)), "a", parents=[S, X] if chance(.4) and h.people[X]["age"] > 32 else [S], ssi=True); kids.append(k); h.ids(k, pick("one", "both", "none"))
    if chance(.3) and a >= 36: k = h.add(pick(18, 19), "s", parents=[S]); kids.append(k); h.ids(k, pick("one", "both", "none"))
    if chance(.3): h.add(R.randint(24, 60), "u", assets=pick(0, 0, 2900), wages=pick(0, 0, 1000)); h.kind += ", another adult"
    h.people[S]["support_for"] = pick(kids, kids[:1], kids[1:] or kids)
    h.count(pick(.7, 1)); w = [0, 0, 0, 200, 400, 641.25, 1000, 1500, 2500]; h.months(X, R.choice(w), R.choice(w), R.randint(1, 11)); return h.done()


def compact_second_family():
    """A parent with children, and a grown daughter or sister from a Compact state with a child, on one return or two; the entries often don't show whose the child is."""
    a = R.randint(38, 60); h = Home("Compact child"); A = h.add(a, "a", wages=pick(0, 0, 300, 900), assets=pick(0, 0, 0, 2900), cofa=chance(.3))
    m = pick("one", "both", "none")
    for _ in range(pick(1, 1, 2)): k = h.add(R.randint(0, min(17, a - 18)), "a", parents=[A], cofa=chance(.3)); h.ids(k, m)
    if chance(.5):
        B = h.add(R.randint(18, a - 16), "b", parents=[A], wages=pick(0, 0, 400, 1500, 2900), cofa=chance(.7)); h.ids(B, pick("one", "both", "none")); h.kind += " of a grown daughter"
        k = h.add(R.randint(0, max(0, min(17, h.people[B]["age"] - 16))), pick("a", "a", "b"), parents=[B], cofa=chance(.8)); h.ids(k, pick("one", "other", "other", "none", "none"))
    else:
        h.people[1]["cofa"] = True; h.kind += " beside a grown sibling"
        B = h.add(R.randint(18, a - 16), "b", parents=[A], wages=pick(0, 0, 400, 1500, 2900), cofa=chance(.5)); h.ids(B, pick(m, m, "one", "none"))
    h.count(pick(0, .5, 1)); return h.done()


def mixed():
    """Anybody with anybody: a mother with children, a partner, another adult with a child, SSI, support, Compact residents, changing wages."""
    year = pick(2024, 2024, 2024, 2022); h = Home("mixed", year); a = R.randint(20, 54); C_ = year == 2024 and chance(.2)
    A = h.add(a, "a", wages=R.choice(WAGES), assets=R.choice(SAVINGS)); X = B = None; husband = False
    if chance(.55): x = max(18, a + R.randint(-10, 12)); husband = chance(.3); X = h.add(x, "a" if husband else "x", wages=R.choice(WAGES), assets=R.choice(SAVINGS)); h.kind += ", husband" if husband else ", second adult"
    mode = pick("one", "both", "none", None); father = X is not None and chance(.65); kids = []
    for _ in range(pick(1, 1, 2, 2, 3)):
        age = R.randint(0, max(0, min(17, a - 16))); his = father and chance(.8) and h.people[X]["age"] - age >= 14
        k = h.add(age, "a", parents=[A, X] if his else [A], step=[X] if husband and not his else []); kids.append(k); h.ids(k, mode or pick("one", "both", "other", "swap", "none"))
        if age >= 15 and chance(.4): h.people[k].update(wages=pick(500, 1500, 3000), k12=chance(.5))
    if husband: h.marry(A, X)
    if chance(.45):
        kin = pick("sister", "friend", "uncle", "daughter" if a >= 36 else "sister", "mother" if a <= 40 else "friend"); h.kind += ", " + kin
        age = R.randint(18, a - 16) if kin == "daughter" else min(64, a + R.randint(16, 30)) if kin == "mother" else R.randint(18, 60)
        B = h.add(age, "b", wages=R.choice(WAGES), assets=R.choice(SAVINGS), parents=[A] if kin == "daughter" else [])
        if kin == "daughter": h.ids(B, pick("one", "both", "none"))
        if kin == "mother": h.people[A]["parents"] = [B]; h.ids(A, pick("one", "both", "other", "none"))
        if kin in ("sister", "uncle") and chance(.6): h.people[A]["id1"] = h.people[B]["id1"] = 88
        if kin != "mother" and chance(.4): k = h.add(R.randint(0, max(0, min(17, age - 16))), pick("a", "b", "b"), parents=[B]); h.ids(k, pick("one", "both", "other", "none")); h.kind += " with a child"
    for i, p in enumerate(h.people):
        if p["age"] < 18 and chance(.12): p["ssi"] = True; p["wages"] = 0
        if C_ and chance(.5): p["cofa"] = True
    if chance(.2):
        h.people[A].update(ssi=True, wages=0); h.kind += ", SSI"
        if chance(.7): h.people[A].update(support=R.choice(SUPPORT), support_for=pick(kids, kids[:1], kids[-1:]))
    elif chance(.2): h.people[pick(A, *kids)]["support"] = R.choice(SUPPORT)
    h.count(pick(.5, .8, 1))
    if chance(.5):
        who = R.choice([i for i, p in enumerate(h.people) if p["age"] >= 18 and not p["ssi"]] or [None])
        if who is not None: h.months(who, R.choice(WAGES), R.choice(WAGES), R.randint(1, 11)); h.kind += ", by month"
    return h.done()


NEW = [(two_families, 3000), (support_18, 2500), (stepfathers, 2000), (second_parent_ids, 1500), (man_and_working_child, 2000), (dependent_of_19, 1200)]


def new():
    out = {}
    for maker, n in NEW: out[maker.__name__] = [maker() for _ in range(n)]
    out["by_age_gap"] = [by_age_gap(k % 2 == 1) for k in range(6000)]
    for maker, n in ((support_by_month, 2000), (compact_second_family, 1500), (mixed, 6000)): out[maker.__name__] = [maker() for _ in range(n)]
    return out
