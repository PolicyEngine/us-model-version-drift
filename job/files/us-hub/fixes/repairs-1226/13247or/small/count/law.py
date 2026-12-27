"""SNAP in Oregon by hand, apart from the model: OAR 461-135-0505, 461-160-0400, 461-160-0410, 461-160-0060, 461-155-0180, 461-155-0190 and the notebook's nine steps.
Amounts are exact fractions. A home is a list of people: eligible (True or False), student, old (60 or more), wages and other (a year), and rent and care a year."""
from fractions import Fraction as F
from math import ceil, floor

ALLOT = {26: [298, 546, 785, 994, 1183, 1421, 1571, 1789, 218], 27: [306, 562, 808, 1023, 1217, 1463, 1616, 1841, 225]}
STANDARD = {26: [209, 209, 209, 223, 261, 299], 27: [217, 217, 217, 229, 268, 308]}
CAP = {26: 744, 27: 769}
LEAST = {26: 24, 27: 25}
GUIDE = {2025: (15650, 5500), 2026: (15960, 5680)}
P200 = {2018: None, 2019: [1926, 2607, 3288, 3970, 4651, 5333, 6014, 6695, 681], 2022: [2265, 3052, 3839, 4625, 5412, 6199, 6985, 7772, 787], 2023: [2430, 3287, 4144, 5000, 5857, 6714, 7570, 8427, 857], 2024: [2510, 3407, 4303, 5200, 6097, 6993, 7890, 8787, 897],
        2025: [2609, 3525, 4442, 5359, 6275, 7192, 8109, 9025, 917], 2026: [2660, 3607, 4554, 5500, 6447, 7394, 8340, 9287, 947]}


def half_up(x):
    return floor(x + F(1, 2))


def printed(year, n):
    t = P200[year]
    return t[min(n, 8) - 1] + max(n - 8, 0) * t[8]


def standard(month, n, rate):
    first, more = GUIDE[2026 if month >= 10 else 2025]
    return ceil(rate * F(first + more * (min(n, 8) - 1), 12)) + max(n - 8, 0) * ceil(rate * F(more, 12))


def law(home, month):
    """(benefit, how the state's test comes out, whether an answer isn't settled)"""
    fy = 27 if month >= 10 else 26
    group = [p for p in home["people"] if not p.get("student")]
    n, k = len(group), sum(p["eligible"] for p in group)
    if not k:
        return 0, "nobody", False
    part = lambda p: 1 if p["eligible"] else F(k, n)
    m = lambda x: F(str(x)) / 12
    # the state's test: everybody's whole income, the number in the filing group
    whole = sum(m(p["wages"]) + m(p["other"]) for p in group)
    whole_rounded = sum(half_up(m(p["wages"])) + half_up(m(p["other"])) for p in group)
    limit = printed(2026 if month >= 3 else 2025, n)
    through_state = whole < limit
    unsettled = (whole < limit) != (whole_rounded < limit)
    # the benefit: a part of an ineligible member's income
    earned = sum(half_up(m(p["wages"]) * part(p)) for p in group)
    other = sum(half_up(m(p["other"]) * part(p)) for p in group)
    gross = earned + other
    everyone = len(home["people"])
    costs = F(sum(part(p) for p in group), everyone)
    left = gross - half_up(F(earned, 5)) - STANDARD[fy][min(k, 6) - 1] - half_up(m(home["care"]) * costs)
    left = max(left, 0)
    old = any(p.get("old") and p["eligible"] for p in group)
    shelter = max(half_up(m(home["rent"]) * costs - F(left, 2)), 0)
    if not old:
        shelter = min(shelter, CAP[fy])
    net = max(left - shelter, 0)
    a = ALLOT[fy]
    most = a[min(k, 8) - 1] + max(k - 8, 0) * a[8]
    benefit = max(most - ceil(F(3 * net, 10)), LEAST[fy] if k <= 2 else 0)
    g130, n100 = standard(month, k, F(13, 10)), standard(month, k, F(1))
    usual = (old or gross < g130) and net < n100
    near = (not old and abs(gross - g130) <= 3) or abs(net - n100) <= 3
    if not through_state and near and benefit:
        unsettled = True
    return (benefit if through_state or usual else 0), ("state" if through_state else "usual" if usual else "neither"), unsettled


def person(eligible=True, wages=0, other=0, **more):
    return {"eligible": eligible, "wages": wages, "other": other, **more}


def passes(home):
    """Whether the whole income is below the printed limit for the filing group, and whether rounding could change that."""
    group = [p for p in home["people"] if not p.get("student")]
    amounts = [F(str(p[w])) / 12 for p in group for w in ("wages", "other")]
    limit = printed(home["year"] if home["month"] >= 3 else home["year"] - 1, len(group))
    return sum(amounts) < limit, (sum(amounts) < limit) != (sum(map(half_up, amounts)) < limit)
