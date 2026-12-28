"""Made-up Georgia families and a hand rule for their cash aid from the manual (1205, 1315, 1318, 1319, 1605, 1615, Appendix A). Imports no model.
A home: people = list of dicts. Facts: kind parent/child/other, pay, bill, parents (names), disabled. The rest are the caller's entries."""
import math, random
NEED = {2: 356, 3: 424, 4: 500, 5: 573, 6: 621, 7: 672}
MOST = {2: 235, 3: 280, 4: 330, 5: 378, 6: 410, 7: 444}
CEIL = {2: 659, 3: 784, 4: 925, 5: 1060, 6: 1149, 7: 1243}
cents = lambda x: math.floor(round(x * 100, 6)) / 100

def law(home):
    if "law" in home: return home["law"]   # worked out by hand: a parent without work authorization (1319, 1626)
    P = {p["n"]: p for p in home["people"]}
    kids = [p for p in P.values() if p["kind"] == "child" and (p["age"] < 18 or p["age"] == 18 and p.get("ft"))]
    fit = lambda q: P[q]["pay"] * 7 >= 500 or P[q].get("disabled")   # 1319: $500 in seven months; 1318
    ok = [k for k in kids if len(k["parents"]) < 2 or any(fit(q) for q in k["parents"])]
    # 1205: a child, the child's parents and siblings are one unit; children with no common parent are separate units.
    units = []
    for k in ok:
        u = {k["n"], *k["parents"]}
        for v in [v for v in units if v & u]:
            u |= v; units.remove(v)
        units.append(u)
    total = 0
    for j, u in enumerate(units):
        size = len(u); pay = [P[n]["pay"] for n in u if P[n]["kind"] == "parent"]
        if sum(pay) >= CEIL[size]: continue
        left = sum(cents(max(0, w - 250)) for w in pay)
        mine = lambda p: p["n"] in u or set(p.get("parents", [])) & u or j == 0 and p.get("needs_care")
        care = sum(min(cents(p.get("bill", 0)), 200 if p["age"] < 2 else 175) for p in P.values() if (p["kind"] == "child" and p["age"] < 18 or p.get("needs_care")) and mine(p))
        net = math.floor(round(max(0, left - care), 6) + .5)
        total += 12 * min(MOST[size], max(0, NEED[size] - net))
    return total

def draw(seed=61349):
    r = random.Random(seed); H = []
    top = {1: 659, 2: 784, 3: 925, 4: 1060, 5: 1149}
    def pay(k, two=False, none=.1):
        if r.random() < none: return 0
        return r.randint(260, top[k + two] + 15)
    def kid(i, parents, young=True, **k):
        a = r.choice([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11] if young else [13, 14, 15, 16, 17])
        b = r.choice([0, 50, 80, 100, 130, 150, 175, 200, 225, 250, 300, 350, 400]) if a < 13 else 0
        return dict(n=f"c{i}", kind="child", age=a, pay=0, bill=b, parents=parents, **k)
    def add(kind, people, **k):
        o = list(range(len(people))); r.shuffle(o)
        H.append(dict(kind=kind, people=[people[j] for j in o], **k))
    how = lambda: "C" if r.random() < .6 else "T"
    count = lambda: r.choice([1, 1, 2, 2, 2, 3])
    one = lambda k, lo=20, hi=48: dict(n="p1", kind="parent", age=r.randint(lo, hi), pay=pay(k), head=True)
    for _ in range(130):
        k = count(); add("one parent", [one(k)] + [kid(i, ["p1"], r.random() < .9) for i in range(k)], flag=False, how=how())
    for _ in range(60):
        k = r.choice([1, 2]); t = r.random()
        o = dict(n="o1", kind="other", age=r.randint(60, 85), pay=0) if t < .5 else dict(n="o1", kind="child", age=r.randint(18, 24), pay=0, parents=["p1"], ft=r.random() < .4)
        add("one parent, an adult dependent", [one(k, 37, 50), o] + [kid(i, ["p1"]) for i in range(k)], flag=False, how=how())
    for j in range(80):
        k = r.choice([1, 2]); w = pay(k, True); half = j >= 50
        a = dict(n="p1", kind="parent", age=r.randint(20, 48), pay=w, head=True); b = dict(n="p2", kind="parent", age=r.randint(20, 48), pay=0, spouse=True)
        t = r.random()
        if w > 520 and t < .4: b["pay"] = w // 2; a["pay"] = w - w // 2
        elif t < .6: a["pay"], b["pay"] = 0, w
        if half: a["count"] = k
        add("married couple" + (", a child count for one parent only" if half else ""), [a, b] + [kid(i, ["p1", "p2"], both=half) for i in range(k)], flag=half, how=how())
    def two(k, none=.1, own=.5):
        """The second parent files their own return in half of the homes, otherwise is a dependent on the first one's. Four kinds of work."""
        w = pay(k, True, none); a = dict(n="p1", kind="parent", age=r.randint(20, 48), pay=w, head=True); b = dict(n="p2", kind="parent", pay=0)
        b["age"] = min(60, max(18, a["age"] + r.choice([-6, -4, -3, -2, -1, 0, 0, 1, 1, 2, 2, 3, 4, 5, 7, 10, 14])))
        t = r.random(); s = "nobody works" if not w else "the first works"
        if w and t < .3: b["pay"] = max(1, w // 3); a["pay"] = w - b["pay"]; s = "both work"
        elif w and t < .55: b["pay"], a["pay"] = (w if t < .48 else r.randint(1000, 4000)), 0; s = "only the second works"
        if r.random() < own: b["own"] = True
        return a, b, ("two returns, " if b.get("own") else "one return, ") + s
    def name(a, kids, b=None):
        """How the caller names the first parent only: nothing, parent ids, a child count."""
        t = r.random()
        if t < .5: return
        if t < .75:
            for c in kids: c["ids"] = 1
        else: a["count"] = sum("p1" in c["parents"] for c in kids)
    for _ in range(70):
        k = r.choice([1, 2]); a, b, s = two(k)
        add("unmarried, both named by ids, " + s.split(",")[0], [a, b] + [kid(i, ["p1", "p2"], ids=2) for i in range(k)], flag=False, how=how())
    for _ in range(230):
        k = r.choice([1, 2, 2, 3]); a, b, s = two(k); L = [kid(i, ["p1", "p2"], both=True) for i in range(k)]; name(a, L)
        if b.get("own"):
            t = r.random()
            if t < .15:   # the children are on the second one's return
                for c in L: c["ret"] = "p2"
            elif t < .3: a["count"] = b["count"] = k
        add("unmarried, second one not named, " + s, [a, b] + L, flag=True, how=how())
    for _ in range(50):
        a, b, s = two(2); a["age"] = r.randint(38, 50); b["age"] = r.randint(38, 50); t = r.random(); c = kid(0, ["p1", "p2"], both=True)
        if t < .4: o = dict(n="o1", kind="child", age=r.choice([18, 18, 19, 20, 22]), pay=0, parents=["p1", "p2"], both=True); o["ft"] = o["age"] == 18
        elif t < .7: o = dict(n="o1", kind="child", age=r.choice([18, 19, 20, 22]), pay=0, parents=["p1", "p2"], ft=False)
        else: o = dict(n="o1", kind="other", age=r.randint(60, 85), pay=0)
        add("same with a third adult, " + ("a child marked as living with both" if o.get("both") else "nothing entered about them"), [a, b, o, c], flag=True, how=how())
    for _ in range(170):
        a, b, s = two(2, .35); L = [kid(0, ["p1", "p2"], both=True), kid(1, ["p1"], r.random() < .8)]
        if L[1]["age"] > 12: a["age"] = max(a["age"], L[1]["age"] + 18); b["age"] = max(24, b["age"])
        name(a, L); add("one child of both, one of the first parent, " + s, [a, b] + L, flag=True, how=how())
    for _ in range(60):
        a, b, s = two(3, .5, 1); L = [kid(0, ["p1", "p2"], both=True), {**kid(2, ["p2"]), "ret": "p2"}] + ([kid(1, ["p1"])] if r.random() < .5 else [])
        t = r.random()
        if t < .4: pass
        elif t < .6:
            for c in L: c["ids"] = 1
        elif t < .8: a["count"] = len(L) - 1; b["count"] = 2
        else: a["count"] = len(L) - 1
        add("one child of both and the second parent's own child, " + s, [a, b] + L, flag=True, how=how())
    for _ in range(50):
        k = r.choice([1, 2]); a, b, s = two(k, .8); r.choice([a, b, b])["disabled"] = True; L = [kid(i, ["p1", "p2"], both=True) for i in range(k)]
        if r.random() < .4: L.append(kid(3, ["p1"]))
        name(a, L); add("unmarried, second one not named, one parent disabled", [a, b] + L, flag=True, how=how(), ill=True)
    for _ in range(40):
        k = r.choice([1, 2]); add("a partner who isn't a parent", [one(k), dict(n="o1", kind="other", age=r.randint(20, 48), pay=r.choice([0, 0, 300]), own=r.random() < .4)] + [kid(i, ["p1"]) for i in range(k)], flag=True, how=how())
    for _ in range(50):
        t = r.random(); ids = r.choice([0, 1]); f = kid(1, ["p1"], t < .5, files=True, ids=ids)
        L = [one(2, 37, 50), kid(0, ["p1"], ids=ids), f]
        if r.random() < .35: L.append(dict(n="o1", kind="child", age=r.choice([19, 20, 22]), pay=0, parents=["p1"], ids=ids))
        add("a child who files, " + ("under 13" if f["age"] < 13 else "a teenager"), L, flag=False, how=how())
    for _ in range(10):
        add("mother of 17 who files", [dict(n="p1", kind="parent", age=17, pay=pay(1), head=True, claimed=True, count=1), kid(0, ["p1"])], flag=False, how=how())
    for _ in range(110):   # young parents in a grandparent's home
        young, other = r.choice([(16, 16), (17, 17), (17, 16), (17, 17), (17, 18), (17, 19), (18, 17), (18, 17), (19, 17), (18, 19), (19, 20)])
        g = dict(n="g1", kind="parent", age=r.randint(36, 56), pay=r.choice([0, r.randint(260, 1100), r.randint(260, 1100), r.randint(1200, 4000)]), head=True)
        m = dict(n="m1", kind="child" if young < 18 else "parent", age=young, pay=0, parents=["g1"] if young < 18 else [])
        f = dict(n="f1", kind="parent", age=other, pay=r.choice([0, 0, 400]) if other > 17 else 0, own=r.random() < .6)
        b = dict(n="c0", kind="child", age=r.choice([0, 0, 1, 1, 2]), pay=0, bill=r.choice([0, 100, 200, 300]), parents=["m1", "f1"], both=True)
        L = [g, m, f, b] + ([kid(1, ["g1"])] if r.random() < .6 else []); t = r.random()
        if t < .5: m["count"] = 1
        elif t < .75: b["ids"] = 1
        add("a grandparent, the baby's parents " + ("both under 18" if young < 18 and other < 18 else "one under 18" if min(young, other) < 18 else "18 to 20"), L, flag=True, how=how())
    for _ in range(25):
        young, other = r.choice([(17, 17), (17, 18), (17, 19), (18, 17), (18, 19)])
        m = dict(n="p1", kind="parent", age=young, pay=pay(1, True), head=True); f = dict(n="p2", kind="parent", age=other, pay=0, own=r.random() < .5)
        if r.random() < .5: f["pay"], m["pay"] = m["pay"], 0
        add("parents of 17 to 19 on their own", [m, f, dict(n="c0", kind="child", age=r.choice([0, 1]), pay=0, bill=r.choice([0, 100, 200, 300]), parents=["p1", "p2"], both=True)], flag=True, how=how())
    for _ in range(15):   # facts that the entries don't tell
        add("a grandparent's care inside the total", [dict(n="p1", kind="parent", age=40, pay=r.randint(600, 650), head=True), {**kid(0, ["p1"]), "bill": r.randint(100, 175)}, dict(n="o1", kind="other", age=74, pay=0, bill=r.randint(50, 175), needs_care=True)], flag=False, how="T")
    q = random.Random(13490)   # the 300 random families of the earlier run
    for i in range(300):
        w = q.randint(690, 780); a = q.choice([1, 3, 4, 5]); b = q.randint(6, 11); x = q.choice([0, 50, 100, 175, 200, 300]); z = q.randint(110, 410); t = i < 100
        ps = ["p1", "p2"] if t else ["p1"]
        L = [dict(n="p1", kind="parent", age=35, pay=w, head=True)] + [dict(n=f"c{j}", kind="child", age=g, pay=0, bill=e, parents=ps, **({"both": True} if t else {})) for j, (g, e) in enumerate([(a, x), (b, z)])]
        if t: L.append(dict(n="p2", kind="parent", age=32, pay=0))
        add("earlier run: " + ("two parents, second one not named" if t else "one parent"), L, flag=True, how="C")
    for i, h in enumerate(H): h["i"] = i
    def ex(kind, L, **k): H.append(dict(kind=kind, people=L, i=len(H), **{"flag": True, "how": "C", **k}))
    P = lambda w, g=35, **k: dict(n="p1", kind="parent", age=g, pay=w, head=True, **k)
    S = lambda w, g=32, **k: dict(n="p2", kind="parent", age=g, pay=w, **k)
    C = lambda n, g, u=0, ps=("p1", "p2"), **k: dict(n=n, kind="child", age=g, pay=0, bill=u, parents=list(ps), both=len(ps) > 1, **k)
    fam = lambda w, u, v, g=32: [P(w), C("c0", 3, u), C("c1", 6, v), S(0, g)]
    ex("example: $695, second parent not named", fam(695, 50, 336))
    for w in (924.99, 925, 925.01): ex(f"limit: pay {w} for four", fam(w, 175, 175))
    for v in (174.99, 175, 175.01): ex(f"limit: bill {v}", fam(740.5, 100, v))
    for g in (17, 18): ex(f"limit: the second parent is {g}", fam(695, 50, 336, g))
    def filer(a5, b5, a9, b9, n20=True):
        L = [P(750, 40), C("c0", a5, b5, ["p1"], ids=1), C("c1", a9, b9, ["p1"], ids=1, files=True)]
        return L + ([dict(n="o1", kind="child", age=20, pay=0, parents=["p1"], ids=1)] if n20 else [])
    ex("example: a child of 9 files", filer(5, 175, 9, 175), flag=False); ex("the same, no adult dependent", filer(5, 175, 9, 175, False), flag=False)
    for g in (1, 2): ex(f"limit: the filing child is {g}, bill 200.01", filer(5, 0, g, 200.01), flag=False)
    for g in (17, 18): ex(f"limit: the filing child is {g}, bill 100", filer(5, 100, g, 100), flag=False)
    for own in (True, False):
        s = "two returns" if own else "one return"
        for w in (3000, 925, 924.99, 400, 71.43, 71.42, 0): ex(f"example: second parent ${w}, one child of both, one of the first, {s}", [P(0), S(w, own=own), C("c0", 5), C("c1", 9, 0, ["p1"])])
        for w in (3000, 400, 71.43, 71.42): ex(f"example: second parent ${w}, two children of both, {s}", [P(0), S(w, own=own), C("c0", 5), C("c1", 9)])
        for w in (924.99, 925): ex(f"limit: second parent ${w}, two children of both, $175 each, {s}", [P(0), S(w, own=own), C("c0", 5, 175), C("c1", 9, 175)])
    def teens(m, f, g=45, w=3000, sister=True, **k):
        return [dict(n="g1", kind="parent", age=g, pay=w, head=True), dict(n="m1", kind="child" if m < 18 else "parent", age=m, pay=0, parents=["g1"] if m < 18 else [], count=1), dict(n="f1", kind="parent", age=f, pay=0, own=True), dict(n="c0", kind="child", age=1, pay=0, parents=["m1", "f1"], both=True)] + ([dict(n="c1", kind="child", age=10, pay=0, parents=["g1"])] if sister else [])
    for m, f in ((17, 17), (17, 18), (18, 17), (18, 18), (19, 17)):
        for w in (3000, 400): ex(f"example: grandmother ${w}, baby's mother {m}, father {f}", teens(m, f, w=w))
    for g in (30, 31): ex(f"limit: grandmother of {g}, mother 18, father 17", teens(18, 17, g))
    for t in (12, 13, 17, 18):
        for g in (47, 48): ex(f"limit: first parent 35, second {g}, first one's child of {t} at home", [P(695), S(0, g), C("c0", 3, 50), C("c1", t, 0, ["p1"])])
    for g in (17, 18): ex(f"limit: first parent {g}, second 19 on their own", [P(400, g, count=1), S(0, 19), C("c0", 1, 100)])
    for c in (1, 0): ex("example: nobody works, a child of both, one of the second parent, " + ("a count for the first parent" if c else "nobody named"), [P(0, count=c), S(0, own=True), C("c0", 5), C("c2", 9, 0, ["p2"], ret="p2")])
    ex("example: first parent $400 on the second one's return, nobody named", [{**P(400), "head": False}, {**S(0), "head": True}, C("c0", 5), C("c1", 9)])
    U = lambda w, **k: S(w, undoc=True, **k)
    ex("example: undocumented second parent $400, first $0, two children of both", [P(0), U(400), C("c0", 5), C("c1", 9)], law=0)
    ex("example: undocumented second parent $600, first $0, one child of both, one of the first, two returns", [P(0), U(600, own=True), C("c0", 5), C("c1", 9, 0, ["p1"])], law=2820)
    ex("example: undocumented second parent $0, first $400, two children of both", [P(400), U(0), C("c0", 5), C("c1", 9)], law=3288)
    ex("example: undocumented second parent $600, first $400, two children of both", [P(400), U(600), C("c0", 5), C("c1", 9)], law=1908)
    for i, h in enumerate(H): assert h["i"] == i
    return H
if __name__ == "__main__":
    import collections
    H = draw(); print(len(H), collections.Counter(h["kind"] for h in H)); [law(h) for h in H]
