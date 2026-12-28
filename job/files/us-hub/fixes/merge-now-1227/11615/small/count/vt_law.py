"""Vermont's Reach Up grant for a made-up home, by hand from the rules. Nothing here reads the model.

Rules 2232.1, 2239, 2240, 2242, 2244, 2246, 2250.2 and 2252.3 of the Reach Up Eligibility Rules, Procedure P-2230A and 33 V.S.A. section 1103, amounts in force since October 2021 (needs) and January 2024 (disregards).
"""
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal as D

NEEDS = {1: 644, 2: 942, 3: 1236, 4: 1478, 5: 1733, 6: 1907, 7: 2203, 8: 2458}
HOUSING = {True: 450, False: 400}   # Chittenden County and the other thirteen
SPECIAL, FACTOR, MINIMUM = 90, D("0.496"), 10
FLAT, SHARE, SUPPORT = 350, D("0.25"), 100
CENT = D("0.01")
cents = lambda x: D(x).quantize(CENT, ROUND_HALF_UP)  # noqa: E731


def standard(size, rent, chittenden):
    cap = HOUSING[chittenden]
    rent = D(str(rent))
    return (NEEDS[size] + min(rent, cap) + min(max(rent - cap, 0), SPECIAL)) * FACTOR


def earned(wages):
    """One worker's countable pay in a month: $350 out, then a quarter of the rest, to the cent."""
    left = max(cents(D(str(wages)) / 12) - FLAT, D(0))
    return left - cents(left * SHARE)


def month(h, m):
    """What the state pays in month m (1 to 12), the difference before the minimum, and whether a parent share comes."""
    support = D(str(h["support"][m - 1]))
    other = (D(str(h["pension"])) + D(str(h["interest"]))) / 12
    income = sum((earned(w) for w in h["wages"]), D(0)) + other + max(support - SUPPORT, 0)
    full = standard(len(h["wages"]) + len(h["kids"]), h["rent"], h["chittenden"])
    if not h["kids"] or income >= full:
        return D(0), full - income, False
    share = support > SUPPORT if h["facts"] is None else h["facts"][m - 1]
    grant = (full - income).to_integral_value(ROUND_FLOOR)
    return (grant if share or grant >= MINIMUM else D(0)), full - income, share


def year(h):
    return float(sum(month(h, m)[0] for m in range(1, 13)))
