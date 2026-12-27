"""Homes for the conditions of this round: somebody's true return isn't the entered one, or a couple is claimed on one return.
p.unit and p.role are the truth (who claims whom); p.eu and p.er are what the entries say, p.named is the unit that medicaid_claiming_tax_unit_id names, p.flagged is
claimed_as_dependent_on_another_return. The lawful result comes from law2.py, with the rest of 26 USC 6012(f)(2)(C) and (D) for couples whom somebody claims."""
import random
import homes as H, law2 as L
from homes import STD, SMALL, FPG, limit

NAMES = ["couple claimed on one return", "person claimed from another tax unit", "person claimed by a return that isn't named", "linked child, brother on an unclear return"]
plain = L.must


def must(h, i):
    q = h.p[i]
    if hasattr(h, "apart") and q.spouse is not None and q.wages + q.interest > 0:
        s = h.p[q.spouse]
        if h.apart and s.wages + s.interest > 0: return True                                  # each files a separate return: (f)(2)(C), (a)(1)(A)
        if s.interest > SMALL[h.y] * 100 and s.role == "dep": return True                    # (f)(2)(D)
    return plain(h, i)


L.must = must


class Claims(L.Mine):
    aim = False
    def must(s, i): return s.simple(i) if s.aim else must(s, i)
    def simple(s, i): q = s.p[i]; return q.wages > STD[s.y] * 100 or q.interest > SMALL[s.y] * 100
    def household(s, i): return L.household(s, i)
    def law_parts(s, i): return L.size(s, i), L.income(s, i)
    def entered(s, i):
        q = s.p[i]; m = {j for j, v in enumerate(s.p) if v.eu == q.eu or v.named == q.eu}
        return m | {v.spouse for v in s.p if v.eu == q.eu and v.er != "dep" and v.spouse is not None and s.eflag.get(q.eu)}


def put(h, i, unit, role, home=0, eu=None, er=None): q = h.p[i]; q.unit, q.role, q.home, q.eu, q.er, q.named, q.flagged = unit, role, home, unit if eu is None else eu, er or role, None, False


def build(r, k):
    y = r.choice(list(FPG)); h = Claims(y, NAMES[k]); h.apart = False; h.files, h.flag, h.efiles, h.eflag = {0: True}, {}, {}, {}
    a = h.add(r.randint(38, 62)); put(h, a, 0, "head"); b = None
    if k < 3 and r.random() < .35: b = h.add(r.randint(38, 62)); put(h, b, 0, "spouse"); h.p[a].spouse, h.p[b].spouse = b, a
    links = "none"
    if k < 3:
        for _ in range(r.choices([0, 1, 2], [35, 40, 25])[0]): c = h.add(r.randint(0, 14)); put(h, c, 0, "dep"); h.p[c].parents = [a, b]
    if k == 0:
        s, w = h.add(r.randint(17, 22)), h.add(r.randint(18, 24)); put(h, s, 0, "dep"); put(h, w, 0, "dep", int(r.random() < .15)); h.p[s].parents = [a, b]; h.p[w].parents = [None, None]
        h.p[s].spouse, h.p[w].spouse = w, s; h.apart = r.random() < .4
    if k == 1:
        v = r.choice(["daughter", "daughter", "daughter", "wife", "unmarried"]) if b is None else r.choice(["daughter", "daughter", "unmarried"])
        d = h.add(r.randint(17, 24) if v != "wife" else r.randint(18, 60)); put(h, d, 0, "dep", 0, 1, "head"); h.p[d].named = 0; h.p[d].flagged = r.random() < .5
        if v == "wife": h.p[a].spouse, h.p[d].spouse = d, a; h.eflag[0] = r.random() < .9
        else: h.p[d].parents = [a, b]
        if v == "daughter":
            m = h.add(r.randint(19, 30)); put(h, m, 2, "head", int(r.random() < .15)); h.p[d].spouse, h.p[m].spouse = m, d; h.files[2] = r.random() < .8; h.eflag[2] = r.random() < .7
    if k == 2:
        c = h.add(r.randint(16, 22)); v = r.choice(["parent", "parent", "aunt", "grandmother"]); u = 0 if v == "parent" else 9
        put(h, c, u, "dep", 0, 1, "head"); h.p[c].parents = [a, b]; h.p[c].flagged = True
        if v != "parent": g = h.add(r.randint(40, 63)); put(h, g, 9, "head", int(v == "aunt")); h.files[9] = True
        if r.random() < .3: h.p[c].named = u
    if k == 3:
        h.p[a].age = r.randint(34, 55); m = h.add(r.randint(33, 52)); links = "all"
        for _ in range(r.choice([1, 1, 2])): c = h.add(r.randint(0, 13)); put(h, c, 0, "dep"); h.p[c].parents = [a, m]
        s = h.add(r.randint(15, 18)); h.p[s].parents = [a, m]; v = r.choice(["claimed mother", "uncle", "married", "plain"])
        if v == "claimed mother":
            g = h.add(r.randint(55, 63)); put(h, g, 2, "head", 1); put(h, m, 2, "dep", 0, 1, "head"); h.p[m].named = 2; h.p[m].flagged = r.random() < .5; h.p[m].parents = [g, None]; h.p[g].age = max(h.p[g].age, h.p[m].age + 15)
            put(h, s, 1, "dep"); h.files[2], h.files[1] = True, False; h.efiles[1] = r.random() < .5
        elif v == "uncle":
            g = h.add(r.randint(33, 60)); put(h, g, 1, "head", 1); put(h, s, 1, "dep"); put(h, m, 3, "head", 0, 1, "head"); h.files[1] = h.files[3] = True
        else:
            put(h, m, 1, "head"); put(h, s, 1, "dep"); h.files[1] = r.random() < .8
            if v == "married": h.p[s].age = 18; w = h.add(r.randint(18, 22)); put(h, w, 1, "dep", 1); h.p[w].parents = [None, None]; h.p[s].spouse, h.p[w].spouse = w, s
    for q in h.p: q.absent = 1 if q.parents and None in q.parents else None
    for u in {q.unit for q in h.p}: h.files.setdefault(u, True); h.flag[u] = False
    for u in {q.eu for q in h.p}: h.efiles.setdefault(u, h.files.get(u, False)); h.eflag.setdefault(u, False)
    count = r.random() < .85
    for i, q in enumerate(h.p): q.own = sum(i in L.parents(h, j) and h.together(i, j) for j in range(len(h.p))) if count else 0; q.linked = links == "all" and bool(q.parents)
    h.roles = r.random() < .5 or k == 3
    return h


def money(h, r):
    y = h.y; std = STD[y] * 100; n = len(h.p); every = range(n); home = {j for j in every if h.p[j].home == 0}
    for q in h.p:
        q.wages = q.ss = q.interest = 0; v = r.random()
        if q.age < 15 or v < (.2 if q.age < 25 else .5): continue
        if v < .85: q.wages = r.choice([r.randint(100, 60000), r.randint(60000, 1200000), r.randint(200000, std - 5000), r.randint(std + 5000, 3000000)])
        elif v < .93: q.interest = r.choice([r.randint(5000, 90000), r.randint(140000, 400000)])
        else: q.ss = r.randint(200000, 1500000)
    kids = [j for j in every if h.p[j].age < 14]; k = NAMES.index(h.kind); i = r.choice([0, 0, *kids, *every] if k < 3 else [*kids, *kids, *every])
    s = r.choice([h.entered(i), h.entered(i), h.household(i), home] if k < 3 else [home, home, h.household(i), h.entered(i)])
    size = len(s) + r.choice([0, 0, 0, 0, 1]); lo, hi = limit(y, size, h.p[i].pct, False), limit(y, size, h.p[i].pct)
    grown = [j for j in s if h.p[j].age > 24 and h.p[j].er != "dep"]
    if lo == hi or not grown: return False
    j = r.choice(grown); q = h.p[j]; left = r.random() < .85; out = lambda v: left and (h.p[v].er == "dep" or h.p[v].named is not None or h.p[v].age < 19) and not h.simple(v)
    goal = r.randint(lo + 6, hi - 6) if r.random() < .9 else r.randint(max(0, lo - 60000), hi + 60000); x = goal - sum(h.p[v].magi for v in s if v != j and not out(v)) - q.ss - q.interest
    if x < 0: return False
    q.wages = x
    for q in h.p:
        for t in (std, 2 * std, SMALL[y] * 100, SMALL[y] * 100 + 45000):
            if abs(q.wages - t) < 100 or abs(q.interest - t) < 100: return False
        if q.spouse is not None and abs(q.wages + q.interest + h.p[q.spouse].wages + h.p[q.spouse].interest - 2 * std) < 100: return False
        if q.er != "dep" and (q.wages > std or q.interest > std):
            if not h.files.get(q.unit) and q.role != "dep": return False
            h.efiles[q.eu] = True
    for v in every:                                                 # more than a few cents from every limit
        for m in (s, home, h.entered(v), h.household(v)):
            for x in (L.income(h, v), sum(h.p[j].magi for j in m), sum(h.p[j].magi for j in m if not out(j))):
                for g in range(1, n + 3):
                    if min(abs(x - limit(y, g, h.p[v].pct, o)) for o in (True, False)) < 6: return False
    return True


def draw(n, seed, k):
    r = random.Random(f"{seed} {k}"); hs = []
    while len(hs) < n:
        h = build(r, k); h.set = "kinds of this round"; h.group = NAMES[k]
        for _ in range(15):
            if money(h, r): hs.append(h); break
    return hs


def show(h):
    return f"{h.y} apart={h.apart} files={h.efiles} flag={h.eflag} " + " | ".join(f"p{i} {q.age} home{q.home} true {q.unit}{q.role[0]} entered {q.eu}{q.er[0]} named {q.named} flagged {q.flagged} wed {q.spouse} parents {q.parents} own {q.own} w{q.wages / 100:.2f} s{q.ss / 100:.0f} i{q.interest / 100:.0f}" for i, q in enumerate(h.p))


def situation(hs):
    y = str(hs[0].y); people, units, wed, homes_, base = {}, {}, {}, {}, 0; at = lambda **k: {a: {y: v} for a, v in k.items()}; ids = []
    for h in hs:
        num = lambda u: base * 100 + u + 1
        for i, q in enumerate(h.p):
            v = dict(person_id=base + i + 1, age=q.age)
            if h.roles or q.er == "dep": v["is_tax_unit_dependent"] = q.er == "dep"
            if q.own: v["own_children_in_household"] = q.own
            if q.flagged: v["claimed_as_dependent_on_another_return"] = True
            if q.named is not None: v["medicaid_claiming_tax_unit_id"] = num(q.named)
            for a, x in (("employment_income", q.wages), ("social_security_retirement", q.ss), ("taxable_interest_income", q.interest)):
                if x: v[a] = x / 100
            if q.linked:
                for a, j in enumerate(q.parents, 1): v[f"parent_{a}_id"] = base + j + 1 if j is not None else 90000000 + base * 10 + a
            people[f"p{base + i}"] = at(**v); ids.append((h, i))
        for u in sorted({q.eu for q in h.p}):
            units[f"t{base}_{u}"] = {"members": [f"p{base + j}" for j, q in enumerate(h.p) if q.eu == u], **at(tax_unit_id=num(u), medicaid_expects_to_file=h.efiles[u]), **(at(cohabitating_spouses=True) if h.eflag[u] else {})}
        done = set()
        for i, q in enumerate(h.p):
            if i in done: continue
            m = [i] if q.spouse is None else [i, q.spouse]; done |= set(m); wed[f"m{base + i}"] = {"members": [f"p{base + j}" for j in m]}
        for g in sorted({q.home for q in h.p}): homes_[f"h{base}_{g}"] = [f"p{base + j}" for j, q in enumerate(h.p) if q.home == g]
        base += len(h.p)
    return dict(people=people, tax_units=units, marital_units=wed, families={k: {"members": m} for k, m in homes_.items()},
                households={k: {"members": m, "state_code": {y: "CA"}} for k, m in homes_.items()}), ids
