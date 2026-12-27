"""Made-up homes: true relations, homes and returns first, then the entries a user could type. The lawful Medi-Cal result is my own reading of
42 CFR 435.603(b), (d), (f) and 26 USC 6012(a)(1), (f), worked out from the truth only. No model result is used here."""
import random

FPG = {2022: (13590, 4720), 2023: (14580, 5140), 2024: (15060, 5380), 2025: (15650, 5500), 2026: (15960, 5680)}
STD = {2022: 1295000, 2023: 1385000, 2024: 1460000, 2025: 1575000, 2026: 1610000}
LOW = {2022: 115000, 2023: 125000, 2024: 130000, 2025: 135000, 2026: 135000}
PLUS = {2022: (40000, 175000, 140000), 2023: (40000, 185000, 150000), 2024: (45000, 195000, 155000), 2025: (45000, 200000, 160000), 2026: (45000, 205000, 165000)}


def limit(y, n, pct, twice=True):
    a = FPG[y][0] + FPG[y][1] * (n - 1)
    return -(-(-(-a // 12)) * pct // 100) * 1200 if twice else -(-a * pct // 1200) * 1200


class Q:
    def __init__(s, age, home=0, par=(), blind=False):
        s.age, s.home, s.par, s.blind = age, home, list(par), blind
        s.spouse = s.ret = s.claim = s.out = None; s.w = s.n = s.ss = 0; s.eu = s.named = None; s.er = "head"; s.flag = False; s.own = 0; s.link = False
    magi = property(lambda s: s.w + s.n + s.ss)
    young = property(lambda s: s.age < 19)
    pct = property(lambda s: 266 if s.age < 19 else 138)


class Home:
    def __init__(s, y): s.y, s.p, s.r, s.apart, s.files, s.cohab, s.status = y, [], {}, False, {}, {}, {}
    def add(s, *a, **k): s.p.append(Q(*a, **k)); return len(s.p) - 1
    # ---- law ----
    def near(s, i, j): return s.p[i].home == s.p[j].home
    def mate(s, i): j = s.p[i].spouse; return {j} if j is not None and s.near(i, j) else set()
    def nat(s, i): return {j for j in s.p[i].par if j is not None}
    def parents(s, i): n = s.nat(i); return n | {s.p[j].spouse for j in n if s.p[j].spouse is not None and s.p[j].spouse != i}
    def filers(s, k): return set(s.r[k][0])
    def taxpayer(s, k):
        m = s.filers(k) | {j for j, q in enumerate(s.p) if q.claim == k}
        for j in s.filers(k): m |= s.mate(j)
        return m
    def alone_rule(s, i):                                                                     # (f)(3)
        m = {i} | s.mate(i) | {j for j, q in enumerate(s.p) if q.young and i in s.parents(j) and s.near(i, j)}
        if s.p[i].young:
            m |= {j for j in s.parents(i) if s.near(i, j)}
            m |= {j for j, q in enumerate(s.p) if j != i and q.young and s.near(i, j) and s.parents(i) & s.parents(j)}
        return m
    def household(s, i):
        """members, and the return whose household it is (None under (f)(3))"""
        q = s.p[i]; c = q.claim
        if c == "out": return s.alone_rule(i), None                                         # a relative who isn't a parent, or a parent elsewhere of a child under 19
        if c is not None:
            f = s.filers(c)
            if q.spouse in f: return s.taxpayer(c) | s.mate(i), c
            if s.parents(i) & f:
                here = {j for j in s.parents(i) if s.near(i, j)}
                if q.young and ((f & here and here - f) or (here and not f & here)): return s.alone_rule(i), None     # (f)(2)(ii), (iii)
                return s.taxpayer(c) | s.mate(i), c
            return s.alone_rule(i), None                                                     # (f)(2)(i)
        if s.r[q.ret][1] or (q.young and s.must(i)): return s.taxpayer(q.ret), q.ret          # also an unclaimed child who must file
        return s.alone_rule(i), None
    def separate(s, i):
        """does the spouse of i make a separate return?"""
        j = s.p[i].spouse
        if j is None: return False
        v = s.p[j]
        if v.claim is not None: return s.apart and v.w + v.n > 0
        return s.r[v.ret][1] and i not in s.r[v.ret][0]
    def must(s, i):
        q = s.p[i]; y = s.y; g = q.w + q.n; std = STD[y]; dep = q.claim is not None or q.young; wed = q.spouse is not None
        basic = max(LOW[y], min(std, q.w + PLUS[y][0])) if dep else std; add = PLUS[y][2 if wed else 1]; old, blind = q.age >= 65, q.blind
        if y < 2026:                                                                         # section 6012(f)
            if not wed: return g > basic + add * (old + blind)
            if g <= 0: return False
            v = s.p[q.spouse]; both = 2 * std + add * (old + blind + (v.age >= 65) + v.blind)
            d = any((x.claim is not None or x.young) and x.n > LOW[y] for x in (q, v))
            return g + v.w + v.n > both or not s.near(i, q.spouse) or s.separate(i) or d
        if dep and (q.n > LOW[y] + add * (old + blind) or g > basic + add * (old + blind)): return True          # (a)(1)(C)
        if not wed: return g >= basic + add * old                                               # (A)(i), (B): age only
        v = s.p[q.spouse]
        return g + v.w + v.n >= 2 * std + add * (old + (v.age >= 65)) or not s.near(i, q.spouse) or s.separate(i) or v.claim is not None
    def income(s, i):
        m, k = s.household(i); t = 0
        for j in m:
            q = s.p[j]
            if not s.must(j):
                if q.claim == "out" and q.out == "parent": continue
                if any(j in s.household(z)[0] for z in s.parents(j)): continue                # (d)(2)(i)
                if k is not None and q.claim == k and not (s.parents(j) & s.filers(k)) and q.spouse not in s.filers(k): continue     # (d)(2)(ii)
            t += q.magi
        return len(m), t
    def covers(s, i): n, t = s.income(i); return t <= limit(s.y, n, s.p[i].pct)
    # ---- entries ----
    def entered(s, i):
        u = s.p[i].named if s.p[i].named in s.files else s.p[i].eu
        m = {j for j, q in enumerate(s.p) if (q.eu == u and q.named in (None, u)) or q.named == u}
        return m | {q.spouse for q in s.p if q.eu == u and q.er != "dep" and q.spouse is not None and s.cohab.get(u)}
    def show(s):
        w = lambda q: f"{q.age}{'B' if q.blind else ''} h{q.home} ret{q.ret} claim{q.claim}{q.out or ''} | in u{q.eu}{q.er[0]} named{q.named} flag{int(q.flag)} wed{q.spouse} par{q.par}{'L' if q.link else ''} own{q.own} w{q.w / 100:.2f} n{q.n / 100:.0f} s{q.ss / 100:.0f}"
        return f"{s.y} ret{s.r} ufiles{s.files} cohab{s.cohab} status{s.status} apart{s.apart} :: " + " || ".join(f"p{i} {w(q)}" for i, q in enumerate(s.p))


SHAPES = ["single parent", "joint couple", "separate couple", "unmarried parents", "parents in two homes", "stepparent", "three generations"]


def build(r, shape):
    h = Home(r.choice([2022, 2023, 2024, 2025, 2025, 2026, 2026, 2026])); grown = lambda a=30, b=60: r.randint(a, b); h.shape = shape
    def ret(*who, files=.9, k=None):
        k = len(h.r) if k is None else k; h.r[k] = [list(who), r.random() < files]
        for i in who: h.p[i].ret = k
        return k
    def marry(a, b): h.p[a].spouse, h.p[b].spouse = b, a
    kids = []; n = r.choices([0, 1, 2, 3], [15, 40, 30, 15])[0]
    def kid(par, lo=0, hi=23, home=0): i = h.add(r.choice([r.randint(lo, min(hi, 15)), r.randint(min(hi, 16), hi)]) if lo < 16 else r.randint(lo, hi), home, par, r.random() < .15); kids.append(i); return i
    if shape == "single parent": a = h.add(grown()); ret(a); [kid([a, None]) for _ in range(n)]
    elif shape in ("joint couple", "separate couple"):
        a, b = h.add(grown()), h.add(r.choice([grown(), grown(), 17, 18, 18, 20]) if shape == "separate couple" else grown()); marry(a, b)
        if h.p[b].age < 30: h.p[b].par = [None, None]
        if shape == "joint couple": ret(a, b)
        else: ret(a); ret(b); h.p[b].home = int(r.random() < .12)
        [kid([a, b] if r.random() < .7 and h.p[b].age > 29 else [a, None], hi=23 if h.p[a].age > 40 else 9) for _ in range(n)]
    elif shape == "unmarried parents":
        a, b = h.add(grown(33)), h.add(r.choice([grown(33), 18, 20])); ret(a); ret(b, files=.75)
        [kid([a, b], hi=18 if h.p[b].age > 32 else 1) for _ in range(max(1, n))]
        if h.p[b].age < 30: h.p[b].par = [None, None]
    elif shape == "parents in two homes": a, b = h.add(grown(33)), h.add(grown(33), 1); ret(a); ret(b); [kid([a, b], hi=20, home=int(r.random() < .3)) for _ in range(max(1, n))]
    elif shape == "stepparent":
        a, w, x = h.add(grown(30)), h.add(r.choice([17, 18, 18, 19, 25, 40])), h.add(grown(30), 1); marry(a, w); h.p[w].par = [None, None]; ret(a) if r.random() < .6 else None
        if h.p[a].ret is None: ret(a, w)
        else: ret(w, files=.6)
        ret(x); [kid([a, x], hi=9) for _ in range(max(1, n))]
        if r.random() < .3 and h.p[w].age > 24: kid([w, None], hi=5)
    else:
        a, b = h.add(grown(40, 63), int(r.random() < .3)), h.add(r.randint(16, 23), 0, [None, None]); h.p[b].par = [a, None]; ret(a); ret(b, files=.5); [kid([b, None], hi=2) for _ in range(max(1, min(n, 2)))]
        if r.random() < .5:
            c = h.add(r.randint(18, 28)); ret(c)
            for i in kids: h.p[i].par = [b, c]
    base = len(h.p)
    for _ in range(r.choices([0, 1, 2], [45, 40, 15])[0]):                                      # aunts, uncles, cousins, an old relative
        v = r.choice(["aunt", "aunt", "nephew", "old"]); i = h.add(dict(aunt=grown(24, 63), nephew=r.randint(8, 24), old=r.randint(65, 80))[v], int(r.random() < .5) * 2 if v == "aunt" else 0, (), r.random() < .15)
        h.p[i].par = [None, None] if h.p[i].young else []
        ret(i, files=.85 if v == "aunt" else .1)
        if v != "aunt": kids.append(i)
        elif r.random() < .4: c = h.add(r.randint(0, 17), h.p[i].home, [i, None]); kids.append(c); h.p[c].claim = h.p[i].ret if h.r[h.p[i].ret][1] else None
    if shape == "three generations" or shape in ("separate couple", "stepparent", "unmarried parents"):
        for i in range(base):
            if i not in kids and h.p[i].age < 24: kids.append(i)
    for i in [i for i in kids if h.p[i].spouse is None and 17 <= h.p[i].age and r.random() < .22]:         # a married child
        j = h.add(r.randint(17, 28), 0 if r.random() < .8 else 3, [None, None], r.random() < .1); marry(i, j); v = r.random()
        if v < .5: ret(j)
        elif v < .8: ret(j, files=0); kids.append(j)
        else: ret(j, files=0); h.p[j].claim, h.p[j].out = "out", "parent" if h.p[j].young else "other"
    h.apart = r.random() < .35
    # who claims whom
    for i in kids:
        q = h.p[i]
        if q.claim is not None: continue
        good = [h.p[j].ret for j in h.parents(i) if h.p[j].ret is not None and h.r[h.p[j].ret][1] and h.p[j].spouse != i]; others = [k for k, (f, t) in h.r.items() if t and i not in f and all(h.p[j].age > 23 for j in f)]
        joint = q.spouse is not None and h.p[q.spouse].ret == q.ret and q.ret is not None
        v = r.random()
        if joint: continue
        if good and v < .72: q.claim = r.choice(good)
        elif others and v < .85: q.claim = r.choice(others)
        elif v < .93:
            q.claim, q.out = "out", "other"
            if q.young and None in q.par and h.parents(i) and r.random() < .5: q.out = "parent"
    for i, q in enumerate(h.p):                                                               # a claimed person claims nobody and files no return that counts here
        if q.claim is not None and q.ret is not None:
            if len(h.r[q.ret][0]) > 1: q.claim = q.out = None; continue
            h.r[q.ret][1] = False
            for v in h.p:
                if v.claim == q.ret: v.claim = None; v.stay = q.ret
    for i, q in enumerate(h.p):
        if q.claim not in (None, "out") and (not h.r[q.claim][1] or i in h.r[q.claim][0]): q.claim = None
        if q.ret is None: ret(i, files=0)
    # entries
    for i, q in enumerate(h.p):
        q.eu, q.er = q.ret, "head" if h.r[q.ret][0][0] == i else "spouse"; v = r.random(); own = q.ret
        if q.claim == "out": w = r.random(); q.flag = w < .8; q.named = 77 if w > .6 else None
        elif q.claim is not None:
            if v < .66: q.eu, q.er = q.claim, "dep"
            elif v < .86: q.named, q.flag = q.claim, r.random() < .5
            elif v < .93: q.flag = True
            else:
                o = [h.p[j].ret for j in h.parents(i) if h.p[j].ret != q.claim and h.near(i, j) and h.p[j].claim is None]
                if o: q.eu, q.er, q.named = o[0], "dep", q.claim
                else: q.eu, q.er = q.claim, "dep"
        elif q.young and q.spouse is None and hasattr(q, "stay"): q.eu, q.er = q.stay, "dep"
        elif q.young and q.spouse is None:
            o = [h.p[j].ret for j in h.parents(i) if h.near(i, j) and not h.r[h.p[j].ret][1]]
            if o and r.random() < .9: q.eu, q.er = o[0], "dep"
    c = r.random() < .85; ways = r.choice(["all", "all", "none", "none", "some"])
    for i, q in enumerate(h.p):
        q.own = sum(i in h.parents(j) and h.near(i, j) for j in range(len(h.p))) if c else 0
        q.link = bool(q.par) and (q.young or bool(h.nat(i))) and (ways == "all" or (ways == "some" and r.random() < .5))
    for k in h.r:
        f = [i for i in h.r[k][0] if h.p[i].eu == k and h.p[i].er != "dep"]; h.files[k] = h.r[k][1]; h.cohab[k] = False
        if len(f) == 1 and h.p[f[0]].spouse is not None and h.p[h.p[f[0]].spouse].eu != k:
            h.cohab[k] = h.near(f[0], h.p[f[0]].spouse) and r.random() < .85
            if r.random() < .6: h.status[k] = "SEPARATE"
    h.roles = r.random() < .5; h.head = r.random() < .6 and any(q.er == "head" and q.age < 18 for q in h.p)
    if h.status:                                                                              # one entered status makes the model take SINGLE for every other unit
        for k in h.r:
            f = [i for i, q in enumerate(h.p) if q.eu == k and q.er != "dep"]
            if f: h.status.setdefault(k, "JOINT" if len(f) == 2 else "HEAD_OF_HOUSEHOLD" if any(q.eu == k and q.er == "dep" for q in h.p) else "SINGLE")
    return h


def money(h, r):
    y = h.y; std = STD[y]; every = range(len(h.p))
    for i, q in enumerate(h.p):
        q.w = q.n = q.ss = 0; v = r.random(); minor = q.age < 25 or q.claim is not None
        if q.age < 15 or v < (.25 if minor else .4): continue
        if q.age >= 65 and v < .7: q.ss = r.randint(200000, 1500000); continue
        if v < .88: q.w = r.choice([r.randint(500, 60000), r.randint(60000, std - 60000), r.randint(200000, std - 60000), r.randint(std + 5000, std + 200000), r.randint(std + 5000, 3000000)])
        elif v < .95: q.n = r.choice([r.randint(5000, 90000), r.randint(LOW[y] + 5000, 400000)])
        else: q.w, q.n = r.randint(60000, std - 60000), r.randint(5000, 60000)
    i = r.choice([*every, *[j for j in every if h.p[j].er != "dep"], *[j for j in every if h.p[j].young]]); home = {j for j in every if h.near(i, j)}
    s = r.choice([h.entered(i), h.entered(i), home, h.household(i)[0]]); n = len(s) + r.choice([0, 0, 0, 0, 0, 1])
    lo, hi = limit(y, n, h.p[i].pct, False), limit(y, n, h.p[i].pct); grown = [j for j in s if h.p[j].age > 18 and h.p[j].claim is None]
    if lo == hi or not grown: return False
    j = r.choice(grown); left = r.random() < .85
    out = lambda v: left and (h.p[v].er == "dep" or h.p[v].named is not None or h.p[v].young) and h.p[v].w <= std + (PLUS[y][1] if h.p[v].blind else 0) and h.p[v].n <= LOW[y]
    x = r.randint(lo + 60, hi - 60) - sum(h.p[v].magi for v in s if v != j and not out(v)) - h.p[j].n - h.p[j].ss
    if x < 0: return False
    h.p[j].w = x
    for k, (f, t) in h.r.items():
        if not t and any(h.p[i].claim is None and h.must(i) and not h.p[i].young for i in f): return False
    for i, q in enumerate(h.p):
        for t in (std, std + PLUS[y][1], std + PLUS[y][2], 2 * std, LOW[y]):
            if abs(q.w + q.n - t) < 200 or abs(q.w - t) < 200 or abs(q.n - t) < 200: return False
        for m, x in ((len(h.household(i)[0]), h.income(i)[1]), *[(g, sum(h.p[v].magi for v in s if not out(v))) for g in range(1, 9)]):
            if any(abs(x - limit(y, m, q.pct, b)) < 40 for b in (True, False)): return False
    return True


def draw(n, seed):
    r = random.Random(seed); hs = []; per = {s: 0 for s in SHAPES}
    while min(per.values()) < n:
        s = r.choice([x for x in SHAPES if per[x] < n]); h = build(r, s)
        for _ in range(12):
            if money(h, r): hs.append(h); per[s] += 1; break
    return hs


def situation(hs):
    y = str(hs[0].y); people, units, wed, homes, ids, base = {}, {}, {}, {}, [], 0; at = lambda **k: {a: {y: v} for a, v in k.items()}
    for h in hs:
        num = lambda u: base * 100 + u + 1
        for i, q in enumerate(h.p):
            v = dict(person_id=base + i + 1, age=q.age)
            if h.roles or q.er == "dep": v["is_tax_unit_dependent"] = q.er == "dep"
            if h.head: v["is_tax_unit_head"] = q.er == "head"
            if q.blind: v["is_blind"] = True
            if q.own: v["own_children_in_household"] = q.own
            if q.flag: v["claimed_as_dependent_on_another_return"] = True
            if q.named is not None: v["medicaid_claiming_tax_unit_id"] = num(q.named)
            for a, x in (("employment_income", q.w), ("taxable_interest_income", q.n), ("social_security_retirement", q.ss)):
                if x: v[a] = x / 100
            if q.link:
                for a, j in enumerate([*q.par, None][:2], 1): v[f"parent_{a}_id"] = base + j + 1 if j is not None else 90000000 + (base + i) * 10 + a
            people[f"p{base + i}"] = at(**v); ids.append((h, i))
        for u in sorted({q.eu for q in h.p}):
            units[f"t{base}_{u}"] = {"members": [f"p{base + j}" for j, q in enumerate(h.p) if q.eu == u], **at(tax_unit_id=num(u), medicaid_expects_to_file=h.files[u]), **(at(cohabitating_spouses=True) if h.cohab[u] else {}), **(at(filing_status=h.status[u]) if u in h.status else {})}
        done = set()
        for i, q in enumerate(h.p):
            if i in done: continue
            m = [i] if q.spouse is None else [i, q.spouse]; done |= set(m); wed[f"m{base + i}"] = {"members": [f"p{base + j}" for j in m]}
        for g in sorted({q.home for q in h.p}): homes[f"h{base}_{g}"] = [f"p{base + j}" for j, q in enumerate(h.p) if q.home == g]
        base += len(h.p)
    return dict(people=people, tax_units=units, marital_units=wed, families={k: {"members": m} for k, m in homes.items()},
                households={k: {"members": m, "state_code": {y: "CA"}} for k, m in homes.items()}), ids


def batches(hs):
    for y, a, b in sorted({(h.y, h.head, bool(h.status)) for h in hs}):
        mine = [h for h in hs if (h.y, h.head, bool(h.status)) == (y, a, b)]; k = -(-sum(len(h.p) for h in mine) // 3000)
        for j in range(k): yield mine[j::k]
