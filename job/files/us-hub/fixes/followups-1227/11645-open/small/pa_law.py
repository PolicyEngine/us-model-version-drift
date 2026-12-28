"""Pennsylvania Medicaid for older, blind and disabled people, worked out by hand rules in cents and fractions. Reads nothing of the model.

Sources: SSA's manual SI 01415.058 K.2 and PHI01415.010 App. I note 2 (care homes, couple level only in the month of the move), SI 00501.154 and
SI 00835.790 A.2 (domiciliary care), 42 CFR 435.602(a)(2)(iii), 55 Pa. Code 299.36-299.37, 140.232, 178 App. A, 181.14, MA Handbook 319 App. A,
361.51, 369 App. A, 20 CFR 416.1112, 416.1124, 416.1130-416.1147, 42 CFR 435.119 and 435.603. Written before the first result.
A person counts for the year if any month of it qualifies, as every group in the model does.
"""
from fractions import Fraction as F
import math

RATES = {
    2025: dict(one=96700, two=145000, poor1=1565000, poor2=2115000, partb=18500),
    2026: dict(one=99400, two=149100, poor1=1596000, poor2=2164000, partb=20290),
}
ONE = {"P": 63930, "D": 63430, "H": 2210}      # state supplement for one person: personal care, domiciliary care, own home
TWO = {"P": 135740, "D": 134740, "H": 3330}    # for a couple in the same kind of place
dollar = lambda cents: math.ceil(F(cents) / 100) * 100
cent = lambda x: math.floor(F(x) + F(1, 2))


def countable(unearned, earned, extra=0):
    """Monthly countable income: $20, then $65 and half of the rest of the earnings."""
    u, e = F(unearned) + extra, F(earned)
    left = max(2000 - u, 0)
    return max(u - 2000, 0) + max(e - 6500 - left, 0) / 2


def month(p):
    return F(p["pension"] + p["benefits"], 12), F(p["wages"], 12)


def support(p, rate):
    """Help with shelter: a third of the rate plus $20, or the actual value if that is lower."""
    if not p["help"]:
        return 0
    most = cent(F(rate, 3) + 2000)
    return min(most, p["help_value"]) if p["help_value"] else most


def categorical(p):
    return p["age"] >= 65 or p["blind"]


def premium(p, count, poor, year):
    """Part B, unless a Medicare Savings Program pays it: under 135% of the guideline."""
    if p["age"] < 65:
        return 0
    return RATES[year]["partb"] if count >= dollar(F(poor, 12) * F(135, 100)) else 0


def gross(p, year):
    return cent(F(p["pension"] + p["benefits"] + p["wages"], 12)) <= 3 * RATES[year]["one"]


def alone(p, year, others_costs=0):
    """One person's own income and savings: SSI, the supplement, Healthy Horizons, medically needy."""
    if not categorical(p):
        return False
    r = RATES[year]
    u, e = month(p)
    c = countable(u, e, support(p, r["one"]))
    if p["savings"] <= 200000:
        if c < r["one"] or (c < r["one"] + ONE[p["place"]] and gross(p, year)) or c <= dollar(F(r["poor1"], 12)):
            return True
    left = c - F(p["costs"] + others_costs, 12) - premium(p, c, r["poor1"], year)
    return p["savings"] <= 240000 and left <= 42500


def couple(a, b, year, places):
    """Both spouses' income and savings together, at the couple's rate for these places (half of each if they differ)."""
    r = RATES[year]
    (ua, ea), (ub, eb) = month(a), month(b)
    helped = [x for x in (a, b) if x["help"]]
    extra = 0
    if helped:
        most = cent(F(r["two"], 3) + 2000)
        values = [x["help_value"] for x in helped if x["help_value"]]
        extra = min(most, max(values)) if values else most
    c = countable(ua + ub, ea + eb, extra)
    s = a["savings"] + b["savings"]
    group = s <= 300000 and (c < r["two"] or c <= dollar(F(r["poor2"], 12)))
    left = c - F(a["costs"] + b["costs"], 12) - premium(a, c, r["poor2"], year) - premium(b, c, r["poor2"], year)
    group = group or (s <= 320000 and left <= 44200)
    paid = s <= 300000 and c < r["two"] + F(TWO[places[0]] + TWO[places[1]], 2)
    return [group or (paid and gross(x, year)) for x in (a, b)]


def adults(a, b, p, year):
    """The adult group under 65 without Medicare: the couple's income up to 138% of the guideline for two."""
    total = sum(x["pension"] + x["benefits"] + x["wages"] for x in (a, b))
    return p["age"] < 65 and total <= RATES[year]["poor2"] * F(138, 100)


def splits(places):
    """A care home splits a couple, except two spouses who both live in domiciliary care."""
    return "P" in places or places.count("D") == 1


def spouses(a, b, year, move, owes):
    """move: 0 = lived there before this year, else the month of the move. owes[i]: spouse i also owes the other's costs."""
    places = a["place"] + b["place"]
    if not splits(places):
        return couple(a, b, year, places)
    result = [False, False]
    if move < 12:   # at least one month after the month of the move
        result = [alone(a, year, b["costs"] if owes[0] else 0), alone(b, year, a["costs"] if owes[1] else 0)]
    if move:
        result = [x or y for x, y in zip(result, couple(a, b, year, places))]
    if move > 1:
        result = [x or y for x, y in zip(result, couple(a, b, year, "HH"))]
    return [bool(x or adults(a, b, p, year)) for x, p in zip(result, (a, b))]
