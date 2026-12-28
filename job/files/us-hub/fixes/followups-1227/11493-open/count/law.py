"""Virginia TANF by hand, apart from the model. Written before any result.

Amounts are cents. Sources: 22VAC40-295-50 (A, B 23, C, D), TANF Manual chapter 300, PDF pages 29-32 (grants, tests),
37 (a month's income to the cent), 87 (limits), 2025 Appropriation Act Item 327 B ($100 of child support), manual 502.1 (whole
dollars, nothing under $10). The standard deduction is SNAP's for the unit's size; USDA's table for October 2026 did not open,
so that one is the amount that the model holds."""
from fractions import Fraction as Fr
from math import floor
LIMIT = {"II": [524, 767, 966, 1152, 1361, 1522, 1703, 1901, 2068, 2253], "III": [730, 974, 1175, 1361, 1622, 1773, 1960, 2158, 2326, 2509]}
GRANT = {"II": [262, 385, 482, 577, 681, 761, 851, 951, 1035, 1127], "III": [366, 489, 587, 681, 811, 887, 979, 1079, 1164, 1254]}
TOP = {"II": 723, "III": 861}
DEDUCTION = {2025: (204, 217, 254, 291), 2026: (209, 223, 261, 299), 2027: (217, 229, 268, 308)}   # fiscal years: up to 3, 4, 5, 6 or more people
month = lambda year_cents: floor(Fr(year_cents) / 12 + Fr(1, 2))
def counts(person, reading):
    """Does this person's own earned income count? regulation: a student under 18 who isn't the head, no kind of school named. manual305_1: only secondary school."""
    if person["age"] >= 18: return True
    student = {"regulation": ("k12", "full", "part", "less"), "manual305_1": ("k12",)}[reading]
    return person["school"] not in student
def pay(home, fiscal, reading="regulation"):
    people = home["people"]; n = len(people); g = home["group"]
    earned = month(sum(p["wages"] + p["business"] for p in people if counts(p, reading)))
    support, alimony, other = (month(sum(p[k] for p in people)) for k in ("support", "alimony", "other"))
    unearned = support + alimony + other - max(min(support, 10000), min(support + alimony, 5000))
    if earned + unearned > LIMIT[g][n - 1] * 100: return 0
    after = max(earned - DEDUCTION[fiscal][min(max(n, 3), 6) - 3] * 100, 0) * Fr(4, 5)
    net = floor(max(after - month(home["care"]), 0) + unearned + Fr(1, 2))
    if net >= GRANT[g][n - 1] * 100: return 0
    dollars = min(GRANT[g][n - 1] * 100 - net, TOP[g] * 100) // 100
    return dollars if dollars >= 10 else 0
def year_pay(home, year, reading="regulation"):
    return 9 * pay(home, year, reading) + 3 * pay(home, year + 1, reading)
