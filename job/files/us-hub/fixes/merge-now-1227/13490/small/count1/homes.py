"""Made-up Georgia families and a hand rule for their cash aid from the manual (1205, 1315, 1319, 1605, 1615, Appendix A). Imports no model.
A home: people = list of dicts. facts: kind parent/child/other, pay, bill, parents (names). entries: what the caller enters."""
import math, random
NEED = {2: 356, 3: 424, 4: 500, 5: 573, 6: 621, 7: 672}
MOST = {2: 235, 3: 280, 4: 330, 5: 378, 6: 410, 7: 444}
CEIL = {2: 659, 3: 784, 4: 925, 5: 1060, 6: 1149, 7: 1243}

def law(home):
    P = {p["n"]: p for p in home["people"]}
    kids = [p for p in P.values() if p["kind"] == "child" and (p["age"] < 18 or p["age"] == 18 and p.get("ft"))]
    linked = lambda q: P[q]["pay"] * 7 >= 500
    ok = [k for k in kids if len(k["parents"]) < 2 or any(linked(q) for q in k["parents"])]
    if not ok:
        return 0
    unit = {k["n"] for k in ok} | {q for k in ok for q in k["parents"]}
    size = len(unit)
    pay = [P[n]["pay"] for n in unit if P[n]["kind"] == "parent"]
    if sum(pay) >= CEIL[size]:
        return 0
    cents = lambda x: math.floor(round(x * 100, 6)) / 100
    left = sum(cents(max(0, w - 250)) for w in pay)
    care = sum(min(cents(p.get("bill", 0)), 200 if p["age"] < 2 else 175) for p in P.values() if p["kind"] == "child" and p["age"] < 18 or p.get("needs_care"))
    net = math.floor(round(max(0, left - care), 6) + .5)
    return 12 * min(MOST[size], max(0, NEED[size] - net))

def draw(seed=49013):
    r = random.Random(seed); H = []
    top = {1: 659, 2: 784, 3: 925, 4: 1060}
    def pay(k, two=False, none=.1):
        if r.random() < none: return 0
        return r.randint(260, top[k + two] + 15)
    def kid(i, parents, young=True):
        a = r.choice([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11] if young else [13, 14, 15, 16, 17])
        b = r.choice([0, 50, 80, 100, 130, 150, 175, 200, 225, 250, 300, 350, 400]) if a < 13 else 0
        return dict(n=f"c{i}", kind="child", age=a, pay=0, bill=b, parents=parents, dep=True)
    def add(kind, people, **k):
        o = list(range(len(people))); r.shuffle(o)
        H.append(dict(kind=kind, people=[people[j] for j in o], **k))
    how = lambda: "C" if r.random() < .6 else "T"
    def child_count(): return r.choice([1, 1, 2, 2, 2, 3])
    for _ in range(180):
        k = child_count(); p = dict(n="p1", kind="parent", age=r.randint(20, 48), pay=pay(k), head=True)
        add("one parent", [p] + [kid(i, ["p1"], r.random() < .9) for i in range(k)], flag=False, how=how())
    for _ in range(90):
        k = r.choice([1, 2]); p = dict(n="p1", kind="parent", age=r.randint(37, 50), pay=pay(k), head=True)
        t = r.random()
        o = dict(n="o1", kind="other", age=r.randint(60, 85), pay=0, dep=True) if t < .5 else dict(n="o1", kind="child", age=r.randint(18, 24), pay=0, dep=True, parents=["p1"], ft=r.random() < .4)
        add("one parent, an adult dependent", [p, o] + [kid(i, ["p1"]) for i in range(k)], flag=False, how=how())
    for _ in range(60):
        k = r.choice([1, 2]); w = pay(k, True)
        a = dict(n="p1", kind="parent", age=r.randint(20, 48), pay=w, head=True); b = dict(n="p2", kind="parent", age=r.randint(20, 48), pay=0, spouse=True)
        if w > 520 and r.random() < .4: b["pay"] = w // 2; a["pay"] = w - w // 2
        add("married couple", [a, b] + [kid(i, ["p1", "p2"]) for i in range(k)], flag=False, how=how())
    def two(k, none=.1):
        w = pay(k, True, none); a = dict(n="p1", kind="parent", age=r.randint(20, 48), pay=w, head=True); b = dict(n="p2", kind="parent", age=r.randint(20, 48), pay=0, dep=True)
        t = r.random()
        if w and t < .3: b["pay"] = max(1, w // 3); a["pay"] = w - b["pay"]
        elif w and t < .4: b["pay"], a["pay"] = w, 0
        return a, b
    for _ in range(60):
        k = r.choice([1, 2]); a, b = two(k)
        add("unmarried, both named", [a, b] + [{**kid(i, ["p1", "p2"]), "ids": 2} for i in range(k)], flag=False, how=how())
    for _ in range(170):
        k = r.choice([1, 2, 2, 3]) if r.random() < .9 else 1; a, b = two(k); t = r.random()
        if t > .8: a["count"] = k
        add("unmarried, second one not named", [a, b] + [{**kid(i, ["p1", "p2"]), "both": True, "ids": 1 if .6 < t <= .8 else 0} for i in range(k)], flag=True, how=how())
    for _ in range(40):
        a, b = two(2); a["age"] = b["age"] = r.randint(38, 50); t = r.random()
        if t < .4: o = dict(n="o1", kind="child", age=r.choice([18, 18, 19, 20, 22]), pay=0, dep=True, parents=["p1", "p2"], both=True); o["ft"] = o["age"] == 18
        elif t < .7: o = dict(n="o1", kind="child", age=r.choice([18, 19, 20, 22]), pay=0, dep=True, parents=["p1", "p2"]); o["ft"] = False
        else: o = dict(n="o1", kind="other", age=r.randint(60, 85), pay=0, dep=True)
        add("same with a third adult, " + ("a child marked as living with both" if o.get("both") else "nothing entered about them"), [a, b, o, {**kid(0, ["p1", "p2"]), "both": True}], flag=True, how=how())
    for _ in range(50):
        a, b = two(2, .4)
        add("one child of both, one of the first parent", [a, b, {**kid(0, ["p1", "p2"]), "both": True}, kid(1, ["p1"])], flag=True, how=how())
    for _ in range(40):
        k = r.choice([1, 2]); p = dict(n="p1", kind="parent", age=r.randint(20, 48), pay=pay(k), head=True)
        add("a partner who isn't a parent", [p, dict(n="o1", kind="other", age=r.randint(20, 48), pay=r.choice([0, 0, 300]), dep=True)] + [kid(i, ["p1"]) for i in range(k)], flag=True, how=how())
    for _ in range(80):
        p = dict(n="p1", kind="parent", age=r.randint(37, 50), pay=pay(2), head=True); t = r.random(); ids = r.choice([0, 1])
        f = {**kid(1, ["p1"], t < .5), "dep": False, "files": True, "ids": ids}
        if f["age"] >= 13: f["bill"] = 0
        L = [p, {**kid(0, ["p1"]), "ids": ids}, f]
        if r.random() < .35: L.append(dict(n="o1", kind="child", age=r.choice([19, 20, 22]), pay=0, dep=True, parents=["p1"], ids=ids))
        add("a child who files, " + ("under 13" if f["age"] < 13 else "a teenager"), L, flag=False, how=how())
    for _ in range(10):
        m = dict(n="p1", kind="parent", age=17, pay=pay(1), head=True, claimed=True, count=1)
        add("mother of 17 who files", [m, kid(0, ["p1"])], flag=False, how=how())
    for _ in range(15):   # facts that the entries don't tell
        p = dict(n="p1", kind="parent", age=40, pay=r.randint(600, 650), head=True); c = {**kid(0, ["p1"]), "bill": r.randint(100, 175)}
        add("a grandparent's care inside the total", [p, c, dict(n="o1", kind="other", age=74, pay=0, dep=True, bill=r.randint(50, 175), needs_care=True)], flag=False, how="T")
    q = random.Random(13490)   # the 300 random families of the earlier run
    for i in range(300):
        w = q.randint(690, 780); a = q.choice([1, 3, 4, 5]); b = q.randint(6, 11); x = q.choice([0, 50, 100, 175, 200, 300]); z = q.randint(110, 410); t = i < 100
        ps = ["p1", "p2"] if t else ["p1"]
        L = [dict(n="p1", kind="parent", age=35, pay=w, head=True)] + [dict(n=f"c{j}", kind="child", age=g, pay=0, bill=e, parents=ps, dep=True, **({"both": True} if t else {})) for j, (g, e) in enumerate([(a, x), (b, z)])]
        if t: L.append(dict(n="p2", kind="parent", age=32, pay=0, dep=True))
        add("earlier run: " + ("two parents, second one not named" if t else "one parent"), L, flag=True, how="C")
    for i, h in enumerate(H): h["i"] = i
    # the two examples in the texts and their limits
    def ex(kind, L, **k): H.append(dict(kind=kind, people=L, i=len(H), **k))
    fam = lambda w, u, v: [dict(n="p1", kind="parent", age=35, pay=w, head=True), dict(n="c0", kind="child", age=3, pay=0, bill=u, parents=["p1", "p2"], dep=True, both=True), dict(n="c1", kind="child", age=6, pay=0, bill=v, parents=["p1", "p2"], dep=True, both=True), dict(n="p2", kind="parent", age=32, pay=0, dep=True)]
    ex("example 1", fam(695, 50, 336), flag=True, how="C")
    for w in (924.99, 925, 925.01): ex(f"limit: pay {w} for four", fam(w, 175, 175), flag=True, how="C")
    for v in (174.99, 175, 175.01): ex(f"limit: bill {v}", fam(740.5, 100, v), flag=True, how="C")
    for g in (17, 18):
        L = fam(695, 50, 336); L[3]["age"] = g; ex(f"limit: the second parent is {g}", L, flag=True, how="C")
    def filer(a5, b5, a9, b9, n20=True, w=750):
        L = [dict(n="p1", kind="parent", age=40, pay=w, head=True), dict(n="c0", kind="child", age=a5, pay=0, bill=b5, parents=["p1"], dep=True, ids=1), dict(n="c1", kind="child", age=a9, pay=0, bill=b9, parents=["p1"], dep=False, files=True, ids=1)]
        return L + ([dict(n="o1", kind="child", age=20, pay=0, dep=True, parents=["p1"], ids=1)] if n20 else [])
    ex("example 2", filer(5, 175, 9, 175), flag=False, how="C"); ex("example 2, no adult dependent", filer(5, 175, 9, 175, False), flag=False, how="C")
    ex("example 3", filer(5, 0, 1, 200), flag=False, how="C")
    for g in (1, 2): ex(f"limit: the filing child is {g}, bill 200.01", filer(5, 0, g, 200.01), flag=False, how="C")
    for g in (17, 18): ex(f"limit: the filing child is {g}, bill 100", filer(5, 100, g, 100), flag=False, how="C")
    return H
