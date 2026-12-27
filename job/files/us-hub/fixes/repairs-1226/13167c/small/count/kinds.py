"""Kinds of families drawn on purpose: a filer whose spouse's income or home the entries or the model get wrong, and their neighbours.
The lawful result comes from homes.py (42 CFR 435.603 from relations, homes and returns), not from the model."""
import random
import homes as H
from homes import Home, limit, STD, SMALL, FPG

NAMES = ["spouse of 17 or 18 on another return", "spouse entered as a dependent", "spouses in two homes, entered as living together", "filer of 16 or 17",
         "spouse in another home on another return, children", "spouse on her parents' return", "spouse of 19 or older on another return", "couple on one return", "unmarried mother of 17 or 18 on her parents' return, child claimed by the father",
         "parent who claims a married child of 17 to 22"]


def build(r, kind):
    y = r.choice(list(FPG)); h = Home(y, kind); k = NAMES.index(kind); old = [19, 20, 22, 25, 30, 38, 45, 52, 60]
    a = h.add(r.choice([16, 17, 17]) if k == 3 else r.choice(old), student=r.random() < .05)
    b = h.add({0: r.choice([17, 18, 18, 18]), 1: r.choice([17, 18, 18, *old, *old]), 3: r.choice([17, 18, 19, 20, 24]), 5: r.choice([18, 19, 20, 21, 22]), 8: r.choice([17, 18, 18]), 9: r.choice([17, 18, 18, 19, 20, 22])}.get(k, r.choice(old)), student=k in (5, 9) and r.random() < .5)
    if k == 9: h.p[a].age = r.randint(40, 62); h.p[b].parents = [a, None]
    if k < 8: h.p[a].spouse, h.p[b].spouse = b, a
    h.p[a].unit, h.p[a].role = 0, "head"
    if k in (1, 9): h.p[b].unit, h.p[b].role = 0, "dep"
    elif k == 7 or k == 3 and r.random() < .25: h.p[b].unit, h.p[b].role = 0, "spouse"
    elif k in (5, 8): h.p[b].unit, h.p[b].role = 2, "dep"
    else: h.p[b].unit, h.p[b].role = 1, "head"
    if k in (2, 4): h.p[b].home = 1
    if k in (5, 8):                                                 # her parents file and claim her; the couple lives with them or she lives with him alone
        m = h.add(h.p[b].age + r.randint(22, 34)); h.p[m].unit, h.p[m].role = 2, "head"; h.p[b].parents = [m, None]
        if r.random() < .5: h.p[m].home = 1
    if k == 9:                                                      # the child's wife or husband, on a return of their own, or without income or a return
        m = h.add(r.choice([18, 19, 20, 22, 25, 30])); h.p[m].unit, h.p[m].role = 1, "head"; h.p[m].spouse, h.p[b].spouse = b, m
    kids = max(r.choices([0, 1, 2, 3], [45, 30, 18, 7])[0], k in (4, 8))
    for _ in range(kids):
        top = max(0, min(h.p[a].age - (15 if k == 3 else 17), 18)); g = r.randint(0, top); c = h.add(g); q = h.p[c]
        v = r.random() if k != 9 else r.uniform(.6, 1); both = h.p[b].age >= g + 15 and v < .6
        q.parents = [a, b] if both else [a, None] if v < .97 else [None, None]
        q.unit = 1 if k in (0, 2, 3, 4, 6) and both and h.p[b].unit == 1 and r.random() < .15 else 0
        if q.unit == 1 and h.p[b].home: q.home = 1
    for q in h.p: q.absent = 1 if q.parents and None in q.parents else None
    for q in h.p:
        if q.age >= 16 and r.random() < .04: q.preg = 1
    for w in {q.unit for q in h.p}: h.files[w] = True; h.flag[w] = False
    if k in (0, 3, 5, 6) and h.p[b].unit != 0:
        if r.random() < .9:
            h.flag[0] = True
            if k != 5: h.flag[1] = r.random() < .95
    if k == 9: h.flag[1] = r.random() < .8; h.files[1] = r.random() < .8
    if k == 2: h.flag[0] = True; h.flag[1] = r.random() < .85
    if k == 7 and r.random() < .3: h.flag[0] = True
    counts = r.random() < .85
    for i, q in enumerate(h.p): q.own = sum(i in h.par(j) and h.together(i, j) for j in range(len(h.p))) if counts else 0
    h.links = r.choices(["none", "all"], [50, 50] if k in (0, 5, 8) else [80, 20])[0]
    for q in h.p: q.linked = h.links == "all" and bool(q.parents) and any(j is not None for j in q.parents)
    h.roles = r.random() < (.7 if k in (0, 3) else .5)              # False: nobody enters is_tax_unit_dependent: false
    return h


def money(h, r):
    """The spouse mostly has a little; somebody else's wages bring one plausible sum near a limit."""
    y = h.y; std = STD[y] * 100; a, b = 0, 1
    for q in h.p: q.wages = q.ss = q.interest = 0
    s = h.p[b]
    if r.random() < .85: s.wages = r.choice([r.randint(100, 5000), r.randint(5000, 60000), r.randint(60000, 1200000), r.randint(200000, std - 5000), r.randint(std + 5000, 3000000)])
    for q in h.p[2:]:
        if q.age >= 15 and q.unit != 2 and r.random() < .3: q.wages = r.randint(50000, std - 5000)
        if q.unit == 2 and q.role == "head": q.wages = r.randint(std + 5000, 5000000)
        if q.role == "head": q.wages = 0 if not h.files[q.unit] else q.wages or r.randint(100, 4000000)
    unit = set(h.unit(0)); sets = [h.household(a), h.household(a), unit, unit | {b}, h.household(r.randrange(len(h.p)))]
    m = r.choice(sets) | {a}; without = r.random() < .6
    size = len(m) + sum(h.p[j].preg for j in m); who = r.choice([a, a, a, *m])
    lo, hi = limit(y, size, h.p[who].pct, False), limit(y, size, h.p[who].pct)
    if lo == hi: return False
    rest = sum(h.p[j].magi for j in m if j != a and not (h.p[j].role == "dep" and j != b and not h.must(j)) and not (without and j == b and not h.p[b].wages > std))
    goal = r.randint(lo + 6, hi - 6) if r.random() < .85 else r.randint(max(0, lo - 60000), hi + 60000)
    if goal - rest < 0: return False
    h.p[a].wages = goal - rest
    for q in h.p:
        for t in (std, SMALL[y] * 100, SMALL[y] * 100 + 45000):
            if abs(q.wages - t) < 100: return False
    for k in range(len(h.p)):                                       # more than a few cents from every limit
        for v in ({k}, m, unit, unit | {b}, h.household(k)):
            for x in (h.law_parts(k)[1], sum(h.p[j].magi for j in v), sum(h.p[j].magi for j in v if j != b), sum(h.p[j].magi for j in v if h.p[j].wages > std or h.p[j].role != "dep")):
                for g in range(1, len(h.p) + 3):
                    if min(abs(x - limit(y, g, h.p[k].pct, o)) for o in (True, False)) < 6: return False
    return True


def draw(n, seed, kind):
    r = random.Random(f"{seed} {kind}"); hs = []
    while len(hs) < n:
        h = build(r, kind)
        for _ in range(15):
            if money(h, r): hs.append(h); break
    return hs
