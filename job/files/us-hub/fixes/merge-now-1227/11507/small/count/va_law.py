"""Virginia's child care subsidy by hand, month by month. Nothing here reads the model.

Rates: guidance manual of 2023, Appendix F, Level 1, effective 07/01/2023 (pp. 144-158), typed from the page.
Fees: p. 137 (to June 2025) and the scale "in effect as of July 1, 2025" (draft manual of August 2025, p. 153): each child, at most three, at most 7% or 5% of income.
Income limits: Appendix A by locality group, 250% of poverty in Fairfax and Alexandria, 85% of the median income with a child under 6 before school or at redetermination.
"""

INFANT, TODDLER, TWO, PRE, SCHOOL = range(5)
# locality: (group, center full day, center part day, home full day, home part day)
PLACES = {
    "ACCOMACK_COUNTY_VA": (1, (71, 61, 47, 42, 30), (50, 43, 33, 30, 21), 54, 38),
    "VIRGINIA_BEACH_CITY_VA": (2, (71, 61, 47, 42, 30), (50, 43, 33, 30, 21), 54, 38),
    "NORFOLK_CITY_VA": (2, (71, 61, 47, 42, 30), (50, 43, 33, 30, 21), 54, 38),
    "RICHMOND_CITY_VA": (2, (69, 60, 47, 41, 29), (49, 42, 33, 29, 21), 53, 37),
    "HENRICO_COUNTY_VA": (2, (69, 60, 47, 41, 32), (49, 42, 33, 29, 22), 53, 37),
    "CHESTERFIELD_COUNTY_VA": (2, (69, 60, 47, 41, 35), (49, 42, 33, 29, 25), 53, 37),
    "FAIRFAX_COUNTY_VA": (3, (94, 81, 62, 59, 52), (66, 57, 44, 41, 36), 62, 43),
    "ARLINGTON_COUNTY_VA": (3, (94, 81, 70, 70, 59), (66, 57, 49, 49, 41), 62, 43),
    "ALEXANDRIA_CITY_VA": (3, (94, 81, 62, 58, 56), (66, 57, 44, 41, 39), 62, 43),
    "LOUDOUN_COUNTY_VA": (3, (83, 72, 56, 56, 49), (59, 51, 39, 39, 34), 53, 37),
    "PRINCE_WILLIAM_COUNTY_VA": (3, (83, 72, 55, 50, 43), (59, 51, 39, 35, 30), 53, 37),
    "MANASSAS_CITY_VA": (3, (83, 72, 55, 50, 35), (59, 51, 39, 35, 25), 53, 37),
    "ROANOKE_COUNTY_VA": (1, (67, 58, 45, 41, 29), (47, 41, 32, 29, 21), 51, 36),
    "DANVILLE_CITY_VA": (1, (64, 56, 43, 39, 28), (45, 40, 30, 28, 20), 49, 34),
    "AUGUSTA_COUNTY_VA": (1, (70, 61, 47, 42, 30), (49, 43, 33, 30, 21), 53, 38),
    "WISE_COUNTY_VA": (1, (63, 55, 42, 38, 27), (45, 39, 30, 27, 19), 48, 33),
}
WIDE = ("FAIRFAX_COUNTY_VA", "ALEXANDRIA_CITY_VA")
POVERTY = {2024: (15_060, 5_380), 2025: (15_650, 5_500), 2026: (15_960, 5_680)}
MEDIAN = ((2026, 10, 143_516), (2025, 10, 139_167), (2024, 10, 134_005), (2023, 10, 121_130))
NEW_FEES = ((1.0, 5), (1.5, 125), (2.0, 175), (2.5, 225), (3.0, 275), (3.5, 325), (99, 375))
OLD_FEES = ((1.0, 0), (2.0, 60), (3.0, 120), (99, 180))


def group_of(age):
    return INFANT if age < 16 / 12 else TODDLER if age < 2 else TWO if age < 3 else PRE if age < 5 else SCHOOL


def rate(place, center, full, age):
    if place not in PLACES:  # a provider outside Virginia is ineligible for Virginia payment (p. 123)
        return 0
    _, day, part, home, home_part = PLACES[place]
    return (day if full else part)[group_of(age)] if center else (home if full else home_part)


def poverty(year, size):
    first, more = POVERTY[year]
    return first + more * (size - 1)


def median85(year, month, size):
    four = next(v for y, m, v in MEDIAN if (year, month) >= (y, m))
    return 0.85 * four * (0.52 + 0.16 * (min(size, 6) - 1) + 0.03 * max(size - 6, 0)) / 12


def month(h, m, detail=False):
    """The state's payment for month m, from the facts of the home."""
    y = h["year"]
    size = len(h["adults"]) + len(h["kids"])  # a grown child or roommate isn't in the family (p. 56)
    income = (sum(a["wages"] for a in h["adults"]) + h["support_in"] - h["support_out"]) / 12
    line = poverty(y, size) / 12
    active = all(a["hours"] >= 8 for a in h["adults"])
    young = any(k["age"] < 5 for k in h["kids"])  # from 5 the child is at school in these homes
    group = PLACES[h["place"]][0]
    limit = {1: 1.5, 2: 1.6, 3: 1.85}[group] * line
    top = median85(y, m, size)
    if h["place"] in WIDE:
        limit = min(2.5 * line, top)
    if young:
        limit = max(limit, top)
    if h["enrolled"]:
        limit = top
    covered = [k for k in h["kids"] if k["age"] < 13 or (k["age"] < 14 and m <= k["certified"])]
    if not covered or not active or income > limit + 0.005:
        return 0.0
    paid = [(k, rate(k["at"] or h["place"], k["center"], k["hours"] >= 5, k["age"]), k["payable"][m - 1]) for k in covered]
    care = [r * d for _, r, d in paid if r * d > 0]
    new = (y, m) >= (2025, 7)
    fee = 0.0
    if income > 0:
        ratio = income / line
        each = next(f for top_, f in (NEW_FEES if new else OLD_FEES) if ratio <= top_ + 1e-9)
        fee = min(each * min(len(care), 3), (0.05 if new else 0.07) * income)
    if h["tanf"]:
        fee = 0.0
    return max(sum(care) - fee, 0.0)


def year(h):
    return round(sum(month(h, m) for m in range(1, 13)), 2)
