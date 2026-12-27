"""A second reading of the rule, written apart from homes.py: who is in whose Medicaid household (42 CFR 435.603(b), (f)), whose income counts (d), and who
must file (26 USC 6012(a)(1), and (f) for 2018 to 2025). Works on the homes of homes.py: relations, homes and returns only, no entry and no model result."""
from homes import STD, SMALL, Home, limit


def near(h, i, j): return h.p[i].home == h.p[j].home
def child(h, i): return h.p[i].age < 19 or (h.p[i].student and h.p[i].age < 21)
def mate(h, i): s = h.p[i].spouse; return {s} if s is not None and near(h, i, s) else set()
def heads(h, u): return {j for j, q in enumerate(h.p) if q.unit == u and q.role != "dep"}
def natural(h, i): return {j for j in h.p[i].parents if j is not None}
def parents(h, i): n = natural(h, i); return n | {h.p[j].spouse for j in n if h.p[j].spouse not in (None, i)}
def claimant(h, i): return heads(h, h.p[i].unit) if h.p[i].role == "dep" and h.files[h.p[i].unit] else set()


def must(h, i):
    q = h.p[i]; g = q.wages + q.interest; std, small = STD[h.y] * 100, SMALL[h.y] * 100
    if q.role == "dep" or child(h, i):                              # section 63(c)(5): somebody else can claim this person
        if q.interest > small or g > max(small, min(std, q.wages + 45000)): return True
    if g > std or (g == std and h.y == 2026): return True
    if q.spouse is not None and g > 0:
        s = h.p[q.spouse]
        if s.role != "dep" and s.unit != q.unit and h.files[s.unit]: return True          # the spouse makes a separate return
        if not near(h, i, q.spouse): return True                                            # not the same household as their home
        if h.y == 2026 and s.role == "dep" and h.files[s.unit]: return True                 # another taxpayer claims the spouse
        if g + s.wages + s.interest > 2 * std: return True
    return False


def filers(h, u): return {j for j, q in enumerate(h.p) if q.unit == u}.union(*[mate(h, k) for k in heads(h, u)])


def f3(h, i):
    r = {i} | mate(h, i); every = range(len(h.p))
    r |= {j for j in every if near(h, i, j) and child(h, j) and i in parents(h, j)}
    if child(h, i):
        r |= {j for j in parents(h, i) if near(h, i, j)}
        for j in every:
            absent = h.p[i].absent and h.p[i].absent == h.p[j].absent
            if j != i and near(h, i, j) and child(h, j) and (parents(h, i) & parents(h, j) or absent): r.add(j)
    return r


def household(h, i):
    q = h.p[i]; hs = heads(h, q.unit)
    if q.role != "dep":
        if h.files[q.unit] and not (len(hs) == 2 and h.p[i].spouse not in hs): return filers(h, q.unit)     # (f)(1), (f)(4)
        return f3(h, i)
    by = claimant(h, i)
    if not by: return {i} | mate(h, i) if must(h, i) else f3(h, i)                          # nobody claims a dependent of people who don't file
    if q.spouse in by: return filers(h, q.unit)
    mine = parents(h, i) & by
    if not mine: return f3(h, i)                                                            # (f)(2)(i)
    live = {j for j in parents(h, i) if near(h, i, j)}
    if child(h, i) and (not live & by or (len(live) > 1 and not live <= by)): return f3(h, i)      # (f)(2)(iii), (ii)
    return filers(h, q.unit) | mate(h, i)


def income(h, i, loose=False):
    """loose: (d)(2)(ii) leaves out a claimed relative's income in every household that holds the taxpayer, not only in the taxpayer's own household."""
    m = household(h, i); total = 0
    for j in m:
        q = h.p[j]
        if not must(h, j):
            if any(j in household(h, k) for k in parents(h, j)): continue                   # (d)(2)(i)
            by = claimant(h, j)
            if by and j != i and q.spouse not in by and not parents(h, j) & by:             # (d)(2)(ii)
                if (by & m) if loose else (i in by or m == filers(h, q.unit)): continue
        total += q.magi
    return total


def size(h, i): return sum(1 + h.p[j].preg for j in household(h, i))
def covers(h, i, loose=False): return income(h, i, loose) <= limit(h.y, size(h, i), h.p[i].pct)


class Mine(Home):
    """The generators of homes.py aim at limits with the home's own rules: give them these."""
    def must(s, i): return must(s, i)
    def household(s, i): return household(s, i)
    def law_parts(s, i): return size(s, i), income(s, i)
