"""Single households with exact amounts, California 2026, as in the new cases. Wages in cents."""
from homes import Home


def make(name, people, flag=(), y=2026):
    h = Home(y, name); h.set = h.group = "by hand"; h.roles = False; h.links = "none"
    for age, wages, unit, role, home, spouse, parents, own in people:
        i = h.add(age, home); q = h.p[i]; q.wages, q.unit, q.role, q.spouse, q.parents, q.own, q.linked, q.absent = wages, unit, role, spouse, parents, own, False, 1 if None in parents else None
    h.files = {q.unit: True for q in h.p}; h.flag = {u: u in flag for u in h.files}
    return h


def pair(name, a, x, b, z, one=False, dep=False, two_homes=False, flag=(0, 1), roles=False):
    h = make(name, [(a, x, 0, "head", 0, 1, [], 0), (b, z, 0 if one else 1, "dep" if dep else "spouse" if one else "head", int(two_homes), 0, [], 0)], () if one else flag)
    h.roles = roles; return h


def homes():
    k = 2987400; out = []
    for z in (400000, 600, 601, 0): out.append(pair(f"25 with 29,874, wife of 18 with {z / 100:,.2f}, separate returns", 25, k, 18, z))
    for z in (400000, 600, 601): out.append(pair(f"25 with 29,874, wife of 19 with {z / 100:,.2f}, separate returns", 25, k, 19, z))
    for z in (400000, 600, 601): out.append(pair(f"25 with 29,874, wife of 18 with {z / 100:,.2f}, joint return", 25, k, 18, z, one=True))
    out.append(make("mother of 24 with 37,710, child of 3, husband of 18 with 9,000, separate returns", [(24, 3771000, 0, "head", 0, 2, [], 1), (3, 0, 0, "dep", 0, None, [0, None], 0), (18, 900000, 1, "head", 0, 0, [], 0)], (0, 1)))
    for z in (400000, 600, 0): out.append(pair(f"40 with 29,874, wife of 38 with {z / 100:,.2f} entered as his dependent", 40, k, 38, z, one=True, dep=True))
    for z in (400000, 600): out.append(pair(f"40 with 29,874, wife of 38 with {z / 100:,.2f}, joint return", 40, k, 38, z, one=True))
    out.append(pair("45 with 29,874, wife of 44 without income in another home, entered as living together", 45, k, 44, 0, two_homes=True))
    out.append(pair("the same in one home", 45, k, 44, 0))
    out.append(pair("the same in two homes, not entered as living together", 45, k, 44, 0, two_homes=True, flag=()))
    for z in (400000, 1200, 1201): out.append(pair(f"17 with 57,576 entered as no dependent, wife of 20 with {z / 100:,.2f}, separate returns", 17, 5757600, 20, z, roles=True))
    out.append(make("mother of 30 with 29,874, her child of 5, husband of 32 with 20,000 in another home, separate returns", [(30, 2987400, 0, "head", 0, 2, [], 1), (5, 0, 0, "dep", 0, None, [0, 2], 0), (32, 2000000, 1, "head", 1, 0, [], 0)]))
    return out
