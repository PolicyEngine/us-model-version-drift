"""SNAP in Florida by hand, apart from the model: ESS manual 2410.0600 and 2410.0601, rule 65A-1.603, 7 CFR 273.9 to 273.11.
All amounts are whole cents or exact fractions of a cent. A home is a list of people: eligible (True or False), why, student, old, and yearly cents of wages, self-employment (less costs), pension, alimony, support paid and medical costs; rent, care and costs of the business a year; allowance a month."""
from fractions import Fraction as F
from math import ceil, floor

ALLOT = {26: [298, 546, 785, 994, 1183, 1421, 1571, 1789, 218], 27: [306, 562, 808, 1023, 1217, 1463, 1616, 1841, 225]}
STANDARD = {26: [209, 209, 209, 223, 261, 299], 27: [217, 217, 217, 229, 268, 308]}
CAP = {26: 744, 27: 769}
LEAST = {26: 24, 27: 25}
GUIDE = {26: (15650, 5500), 27: (15960, 5680)}


def cent(x):
    """"Perform the division to three decimal positions": the third decides, five to nine up."""
    return floor(x + F(1, 2))


def tenth_first(x):
    """The rounding of the commit before: to a tenth of a cent, then to the cent."""
    return floor(F(floor(x * 10 + F(1, 2)), 10) + F(1, 2))


def net_limit(fy, n):
    first, more = GUIDE[fy]
    return ceil(F(first + more * (min(n, 8) - 1), 12)) + max(n - 8, 0) * ceil(F(more, 12))


def law(home, month, share=cent, twice=False):
    """(benefit in dollars, the way in, near a limit). `share` rounds an amount that is divided. `twice` rounds the month before the share too."""
    fy = 27 if month >= 10 else 26
    everyone = home["people"]
    group = [p for p in everyone if not p.get("student")]
    n, k = len(group), sum(p["eligible"] for p in group)
    if not k:
        return 0, "nobody", False
    # A member who broke a work rule counts whole; another member who can't get SNAP counts for the others' shares.
    part = lambda p: F(1) if p["eligible"] or p.get("why") == "sanction" else F(k, n)

    def divided(year, of):
        return share(cent(F(year, 12)) * of) if twice else share(F(year, 12) * of)

    earned = sum(divided(p.get(w, 0), part(p)) for p in group for w in ("wages", "business"))
    other = sum(divided(p.get(w, 0), part(p)) for p in group for w in ("pension", "alimony"))
    paid = sum(divided(p.get("support", 0), part(p)) for p in group)
    actual = sum(F(p.get(w, 0), 12) * part(p) for p in group for w in ("wages", "business", "pension", "alimony"))
    costs = 1 - sum(1 - (part(p) if not p.get("student") else 0) for p in everyone) / F(len(everyone))
    old = any(p.get("old") and p["eligible"] for p in group)
    medical = cent(F(sum(p.get("medical", 0) for p in group if p.get("old") and p["eligible"]), 12))
    gross = earned + other
    left = max(gross - cent(F(earned, 5)) - 100 * STANDARD[fy][min(k, 6) - 1] - divided(home["care"], costs) - paid - max(medical - 3500, 0), 0)
    shelter = max(divided(home["rent"], costs) + 100 * home.get("allowance", 0) - cent(F(left, 2)), 0)
    if not old:
        shelter = min(shelter, 100 * CAP[fy])
    net = max(left - shelter, 0)
    a = ALLOT[fy]
    most = a[min(k, 8) - 1] + max(k - 8, 0) * a[8]
    benefit = max(most - ceil(F(cent(F(3 * net, 10)), 100)), LEAST[fy] if k <= 2 else 0)
    first, more = GUIDE[fy]
    state_limit = F(200 * (first + more * (k - 1)), 12)
    n100 = 100 * net_limit(fy, k)
    near = abs(actual - state_limit) <= 300
    if actual <= state_limit:
        return benefit, "state", near
    return (benefit if old and net <= n100 else 0), "usual" if old and net <= n100 else "neither", near or (old and abs(net - n100) <= 300)


def year(home, **how):
    return sum(law(home, m, **how)[0] for m in range(1, 13))
