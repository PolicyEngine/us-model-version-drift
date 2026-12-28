"""New Mexico Works by hand, month by month, from the facts of a home. Written from NMSA 27-2B-3 and 27-2B-8 and 8.102.400, .420, .500, .510, .520 and .620 NMAC.

Assumptions: the group is the parents (or the relative who raises the children) and the children who count; everybody is a citizen; the medical report exists and the unborn child would qualify
unless the home says otherwise; the last three months of a pregnancy are the month of birth and the two before it; the father counts if both attested; school alone decides at 18 (the statute).
The gross limit never binds below: with these deductions a group whose net income is under the standard earns less than 85% of the poverty line.
"""

import math

STANDARD = {1: 327, 2: 439, 3: 549, 4: 663, 5: 775, 6: 887}


def standard(size, year, month):
    return 550 if size == 3 and (year, month) >= (2026, 10) else STANDARD[size]


def counts(kid, month):
    """kid: age, or birthday=(age it turns, month); school: the last month in high school (12 = all year, 0 = none); special: regulated special education with a valid plan."""
    age, before = kid["age"], kid["age"]
    if kid.get("birthday"):
        turns, when = kid["birthday"]
        age, before = (turns if month >= when else turns - 1), (turns if month > when else turns - 1)
    if age < 18:
        return True
    if month > kid.get("school", 0):
        return False
    return before < 19 or (kid.get("special") and age < 22)


def grant(size, year, month, wages, other, two_parents):
    flat = 225 if two_parents else 125
    net = sum(max(w - flat, 0) / 2 for w in wages) + other
    net = math.floor(round(net, 4))
    top = standard(size, year, month)
    return top - net if net < top else 0


def year(h):
    if h["cash"] > 1500 or h["land"] > 2000:
        return 0
    total = 0
    for month in range(1, 13):
        kids = [k for k in h["kids"] if counts(k, month)] if h["caretaker"] else []
        if kids:
            carers = h["carers"]
            total += grant(len(kids) + len(carers), h["year"], month, [c["wages"] for c in carers], h.get("other", 0), len(carers) > 1)
        elif h.get("due") and h.get("verified", True) and h["due"] - 2 <= month <= h["due"]:
            group = [h["carers"][0]] + ([h["father"]] if h.get("father") else [])
            total += grant(len(group), h["year"], month, [c["wages"] for c in group], 0, len(group) > 1)
    return total
