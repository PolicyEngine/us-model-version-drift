"""Made-up California homes and their lawful Medi-Cal result (42 CFR 435.603), worked out from relations, homes and returns, apart from the model.
Truth: relations, homes, returns. Entries: what a user would type, sometimes left out or contradictory."""
import math, random

FPG = {2022: (13590, 4720), 2023: (14580, 5140), 2024: (15060, 5380), 2025: (15650, 5500), 2026: (15960, 5680)}
STD = {2022: 12950, 2023: 13850, 2024: 14600, 2025: 15750, 2026: 16100}
SMALL = {2022: 1150, 2023: 1250, 2024: 1300, 2025: 1350, 2026: 1350}


def limit(y, size, pct, twice=True):
    """Yearly cents: monthly guideline rounded up, times the percentage, rounded up (printed chart); or rounded once (main)."""
    a = FPG[y][0] + FPG[y][1] * (size - 1)                         # dollars
    if twice:
        m = -(-a // 12); return -(-m * pct // 100) * 1200
    return -(-a * pct // 1200) * 1200


class P:
    def __init__(s, age, home=0, student=False, preg=0):
        s.age, s.home, s.student, s.preg = age, home, student, preg
        s.spouse = None; s.parents = []; s.unit = None; s.role = "dep"
        s.wages = s.ss = s.interest = 0                             # cents
        s.e = {}                                                    # entries that differ from the truth
    magi = property(lambda s: s.wages + s.ss + s.interest)
    young = property(lambda s: s.age < 19 or (s.age < 21 and s.student))
    pct = property(lambda s: max(266 if s.age < 19 else 138, 213 if s.preg else 0))


class Home:
    def __init__(s, y, kind): s.y, s.kind, s.p, s.files, s.links, s.flag = y, kind, [], {}, "none", {}
    def add(s, *a, **k): s.p.append(P(*a, **k)); return len(s.p) - 1
    def unit(s, u): return [i for i, q in enumerate(s.p) if q.unit == u]
    def heads(s, u): return [i for i in s.unit(u) if s.p[i].role != "dep"]
    def together(s, i, j): return s.p[i].home == s.p[j].home
    # ---- law ----
    def wed(s, i):
        j = s.p[i].spouse
        return j if j is not None and s.together(i, j) else None
    def par(s, i):
        """Natural and step parents (435.603(b)); None stands for one who isn't here."""
        r = {j for j in s.p[i].parents if j is not None}
        return r | {s.p[j].spouse for j in r if s.p[j].spouse is not None and s.p[j].spouse != i}
    def must(s, i):
        """Section 6012(a)(1) for a person whom a parent could claim. Social Security isn't gross income at these amounts."""
        q = s.p[i]; w, n = q.wages, q.interest
        if q.spouse is not None and w + n >= 500 and s.p[q.spouse].unit != q.unit and s.files.get(s.p[q.spouse].unit) and s.p[q.spouse].role != "dep": return True
        if n > SMALL[s.y] * 100 or w > STD[s.y] * 100 or (s.y == 2026 and w >= STD[s.y] * 100): return True
        return w + n > max(SMALL[s.y] * 100, min(STD[s.y] * 100, w + 45000))
    def taxpayer(s, u):
        m = set(s.unit(u))
        for h in s.heads(u):
            if s.wed(h) is not None: m.add(s.wed(h))
        return m
    def f3(s, i):
        q, m = s.p[i], {i}
        if s.wed(i) is not None: m.add(s.wed(i))
        m |= {j for j, r in enumerate(s.p) if r.young and i in s.par(j) and s.together(i, j)}
        if q.young:
            m |= {j for j in s.par(i) if s.together(i, j)}
            nat = {j for j in s.p[i].parents if j is not None}
            m |= {j for j, r in enumerate(s.p) if j != i and r.young and s.together(i, j) and (s.par(i) & s.par(j) or nat & set(r.parents) or (q.absent and q.absent == r.absent))}
        return m
    def household(s, i):
        q, u = s.p[i], s.p[i].unit; heads = s.heads(u)
        if q.role != "dep":
            if not s.files[u]: return s.f3(i)
            if len(heads) == 2 and s.p[heads[0]].spouse != heads[1]: return s.f3(i)          # can't share a return; each is on their own
            return s.taxpayer(u)
        if not s.files[u]:
            if s.must(i): return {i} | ({s.wed(i)} - {None})
            return s.f3(i)
        by = set(heads)
        if q.spouse in by: r = s.taxpayer(u)
        elif s.par(i) & by:
            here = {j for j in s.par(i) if s.together(i, j)}; nat = {j for j in q.parents if j is not None}
            both = len(nat) == 2 and nat <= here and not nat <= by
            both |= len(nat) == 1 and len(here) == 2 and not here <= by                       # parent and step parent, separate returns
            if q.young and (both or not (here & by)): return s.f3(i)
            r = s.taxpayer(u)
        else: return s.f3(i)
        return r | ({s.wed(i)} - {None})
    def law_parts(s, i):
        m = s.household(i); u = s.p[i].unit; total = 0
        for j in m:
            r = s.p[j]
            out = False
            if not s.must(j):
                if any(j in s.household(k) for k in s.par(j)) and (j != i or m & s.par(j)): out = True                     # (d)(2)(i)
                if r.role == "dep" and s.files[r.unit] and r.spouse not in s.heads(r.unit) and not s.par(j) & set(s.heads(r.unit)) and set(s.heads(r.unit)) & m and j != i: out = True  # (d)(2)(ii)
            total += 0 if out else r.magi
        return len(m) + sum(s.p[j].preg for j in m), total
    def law(s, i):
        n, x = s.law_parts(i); return x <= limit(s.y, n, s.p[i].pct)


def build(r):
    """One home: relations first, then returns, then entries."""
    y = r.choice(list(FPG)); h = Home(y, ""); kind = []
    shape = r.choices(["single", "couple", "separate", "unmarried", "extra adult"], [12, 34, 24, 14, 16])[0]
    age = lambda: r.choice([18, 18, 19, 20, 20, 22, 25, 30, 38, 45, 52, 60])
    a = h.add(age(), student=r.random() < .1); b = None
    if shape != "single":
        b = h.add(age(), student=r.random() < .1)
    if shape in ("couple", "separate"): h.p[a].spouse, h.p[b].spouse = b, a
    if shape == "separate" and r.random() < .15: h.p[b].home = 1; kind.append("apart")
    c = None
    if shape == "extra adult":
        rel = r.choice(["grandparent", "sibling", "nobody"]); kind.append(rel)
        if rel == "grandparent": h.p[b].age = h.p[a].age = r.choice([40, 50, 60]); h.p[a].age = r.choice([19, 22, 25, 30]); h.p[a].parents = [b, None]
    kids = r.choices([0, 1, 2, 3], [25, 38, 27, 10])[0]
    for _ in range(kids):
        g = r.choices([r.randint(0, 15), 16, 17, 18, r.randint(19, 20), r.randint(21, 23)], [40, 8, 10, 22, 10, 10])[0]
        k = h.add(g, student=g > 17 and r.random() < .7); q = h.p[k]
        if min(h.p[a].age, 99 if b is None else h.p[b].age) < g + 14:
            for z in (a, b):
                if z is not None and h.p[z].age < g + 16 and h.p[z].age >= 18: h.p[z].age = min(63, g + r.randint(17, 30))
        v = r.random()
        q.parents = [a, b] if (shape in ("couple", "separate", "unmarried") and v < .75) else [a, None] if v < .93 or b is None else [None, None]
        if v >= .985: q.parents = [None, None]
    for q in h.p: q.absent = None
    for q in h.p[1:]:
        if q.parents and None in q.parents: q.absent = r.choice([1, 1, 2])
    n = len(h.p)
    if kids and r.random() < .05:                                   # an own child of 18+ has a wife or husband in the home
        k = [i for i, q in enumerate(h.p) if q.parents and 17 < q.age < 24 and q.spouse is None and i not in (a, b)]
        if k: s = h.add(r.randint(18, 25)); h.p[s].absent = None; h.p[s].spouse, h.p[k[0]].spouse = k[0], s; kind.append("married child")
    for q in h.p:
        if q.age >= 16 and r.random() < .05: q.preg = r.choice([1, 1, 2])
    # returns
    u = iter(range(99)); ua = next(u); h.p[a].unit, h.p[a].role = ua, "head"
    if b is not None:
        if shape == "couple": h.p[b].unit, h.p[b].role = ua, "spouse"
        elif shape == "extra adult" and r.random() < .15: h.p[b].unit = ua; kind.append("claimed adult")
        elif shape in ("unmarried", "extra adult") and r.random() < .1: h.p[b].unit, h.p[b].role = ua, "spouse"; kind.append("two adults, one unit")
        else: h.p[b].unit, h.p[b].role = next(u), "head"
    for i, q in enumerate(h.p):
        if q.unit is not None: continue
        v = r.random(); grown = q.age >= 18
        if q.spouse is not None and h.p[q.spouse].unit is not None and h.p[q.spouse].role != "dep": q.unit, q.role = (h.p[q.spouse].unit, "spouse") if v < .7 and len(h.heads(h.p[q.spouse].unit)) == 1 else (next(u), "head"); continue
        if grown and v < .22: q.unit, q.role = next(u), "head"
        elif v < .9 or b is None: q.unit = ua
        else: q.unit = h.p[b].unit
        if q.unit != ua and q.role == "dep" and h.p[b].role == "dep": q.unit = ua
    for w in {q.unit for q in h.p}: h.files[w] = r.random() < .55
    if shape == "couple" and r.random() < .12 and h.files[ua]: h.p[b].role = "dep"; kind.append("spouse entered as a dependent")
    # entries
    for w in h.files: h.flag[w] = False
    if shape == "separate":
        f = r.random() < (.75 if "apart" not in kind else .5)
        for z in (a, b): h.flag[h.p[z].unit] = f and r.random() < .97
        if f and "apart" in kind: kind.append("flag though apart")
    elif r.random() < .02: h.flag[ua] = True; kind.append("flag")
    counts = r.random() < .85
    for i, q in enumerate(h.p):
        q.own = sum(i in h.par(j) and h.together(i, j) for j in range(len(h.p))) if counts and r.random() < .96 else 0
    h.links = r.choices(["none", "all", "some"], [68, 25, 7])[0]
    h.kind = ", ".join([shape] + kind + ([] if counts else ["no child count"]) + ([] if h.links == "none" else [h.links + " links"]))
    return h


def money(h, r):
    """Fill in incomes so that the income of some plausible household lies near a limit."""
    y = h.y; n = len(h.p); std = STD[y] * 100
    for q in h.p:
        q.wages = q.ss = q.interest = 0; v = r.random()
        if q.age < 14 or v < .45: continue
        if v < .85: q.wages = r.choice([r.randint(50000, 700000), r.randint(200000, std - 5000), r.randint(std + 5000, 4500000)])
        elif v < .95: q.ss = r.randint(200000, 2400000)
        else: q.interest = r.choice([r.randint(10000, 90000), r.randint(140000, 400000)])
    i = r.randrange(n); unit = set(h.unit(h.p[i].unit)); home = {j for j in range(n) if h.together(i, j)}
    sets = [h.household(i), unit, home, unit | ({h.p[i].spouse} - {None}), home - {r.randrange(n)} | {i}]
    s = r.choices(sets, [4, 3, 1, 2, 1])[0]
    left = r.choice([lambda q: False, lambda q: q.age < 19, lambda q: q.role == "dep", lambda q: q.age < 19 or q.role == "dep"])
    size = len(s) + sum(h.p[j].preg for j in s) + r.choice([0, 0, 0, 0, 0, 1])
    lo, hi = limit(y, size, h.p[i].pct, False), limit(y, size, h.p[i].pct)
    if lo == hi: return False
    j = r.choice(sorted(s)); q = h.p[j]
    if q.age < 15: return False
    out = lambda k: left(h.p[k]) and not h.must(k)
    for _ in range(3):
        rest = sum(h.p[k].magi for k in s if k != j and not out(k))
        goal = r.randint(lo + 6, hi - 6) if r.random() < .85 else r.randint(lo - 60000, hi + 60000)
        x = goal - rest - q.magi + (q.wages if h.files[q.unit] or q.role == "dep" or r.random() < .3 else q.ss)
        if x < 0: return False
        if h.files[q.unit] or q.role == "dep" or q.ss == 0 and x < std - 5000: q.wages = x
        else: q.ss = x
        break
    for k, q in enumerate(h.p):                                     # nobody at a filing limit, and units without a return needn't file
        for t in (std, SMALL[y] * 100):
            if abs(q.wages - t) < 100 or abs(q.interest - t) < 100: return False
        if not h.files[q.unit] and q.role != "dep" and (q.wages > std or q.interest > std or q.ss > 5000000): return False
    for k in range(n):                                              # more than a few cents from the limits, by the law and by other plausible sets
        for m in (s, unit, home, h.household(k)):
            for z in (0, 1):
                for x in (h.law_parts(k)[1], sum(h.p[v].magi for v in m), sum(h.p[v].magi for v in m if not out(v))):
                    for g in range(max(1, len(m)), len(m) + 3):
                        for once in (True, False):
                            if abs(x - limit(y, g, h.p[k].pct, once)) < 6: return False
    return True


def entries(h, base):
    """YAML pieces for one home. base = number of people before it."""
    b = lambda v: "true" if v else "false"; n = len(h.p); who, units, wed, homes = [], [], [], []
    for i, q in enumerate(h.p):
        v = {"person_id": base + i + 1, "age": q.age}
        if q.student: v["is_full_time_student"] = "true"
        if q.preg: v["current_pregnancies"] = q.preg; v["is_pregnant"] = "true"
        v["is_tax_unit_dependent"] = b(q.role == "dep")
        if q.own: v["own_children_in_household"] = q.own
        for k, x in (("employment_income", q.wages), ("social_security_retirement", q.ss), ("taxable_interest_income", q.interest)):
            if x: v[k] = f"{x // 100}.{x % 100:02d}"
        if q.parents and q.linked:
            for k, j in enumerate(q.parents, 1): v[f"parent_{k}_id"] = base + j + 1 if j is not None else 900000 + base * 10 + (q.absent or 0) + k
        who.append(f"      p{base + i}: {{{', '.join(f'{a}: {c}' for a, c in v.items())}}}")
    for u in sorted(h.files):
        units.append(f"      t{base}_{u}: {{members: [{', '.join(f'p{base + j}' for j in h.unit(u))}], medicaid_expects_to_file: {b(h.files[u])}{', cohabitating_spouses: true' if h.flag[u] else ''}}}")
    done = set()
    for i, q in enumerate(h.p):
        if i in done: continue
        m = [i] if q.spouse is None else [i, q.spouse]; done |= set(m)
        wed.append(f"      m{base + i}: {{members: [{', '.join(f'p{base + j}' for j in m)}]}}")
    for g in sorted({q.home for q in h.p}):
        homes.append((f"h{base}_{g}", [f"p{base + j}" for j, q in enumerate(h.p) if q.home == g]))
    return who, units, wed, homes


def batch(hs, name, out):
    """One case. out: list of (variable, values for all people)."""
    who, units, wed, homes, base = [], [], [], [], 0
    for h in hs:
        w, u, m, g = entries(h, base); who += w; units += u; wed += m; homes += g; base += len(h.p)
    assert base < 1000, base
    fam = [f"      {k}: {{members: [{', '.join(m)}]}}" for k, m in homes]; hh = [f"      {k}: {{members: [{', '.join(m)}], state_code: CA}}" for k, m in homes]
    s = f"- name: {name}\n  period: {hs[0].y}\n  input:\n    people:\n" + "\n".join(who) + "\n    tax_units:\n" + "\n".join(units) + "\n    marital_units:\n" + "\n".join(wed)
    s += "\n    families:\n" + "\n".join(fam) + "\n    households:\n" + "\n".join(hh) + "\n  output:\n"
    return s + "".join(f"    {v}: [{', '.join(map(str, x))}]\n" for v, x in out) + "\n"


def show(h):
    r = []
    for i, q in enumerate(h.p):
        m = "".join(f" {k}={getattr(q, k) / 100:.2f}" for k in ("wages", "ss", "interest") if getattr(q, k))
        r.append(f"p{i} {q.age}{'s' if q.student else ''}{' preg' + str(q.preg) if q.preg else ''} u{q.unit}{q.role[0]}{' home' + str(q.home) if q.home else ''}{' sp' + str(q.spouse) if q.spouse is not None else ''}{' par' + str(q.parents) if q.parents else ''}{' linked' if q.linked and q.parents else ''}{' own' + str(q.own) if q.own else ''}{m}")
    return f"[{h.y}] {h.kind} | files {h.files} flag {[u for u, f in h.flag.items() if f]} | " + "; ".join(r)


def draw(n, seed):
    r = random.Random(seed); hs = []
    while len(hs) < n:
        h = build(r)
        for i, q in enumerate(h.p): q.linked = bool(q.parents) and any(j is not None for j in q.parents) and (h.links == "all" or (h.links == "some" and r.random() < .5))
        for _ in range(12):
            if money(h, r): hs.append(h); break
    return hs
