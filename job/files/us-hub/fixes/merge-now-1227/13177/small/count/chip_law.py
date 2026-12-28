"""By hand: who has separate CHIP and what a year of it is worth. Reads no model code.

Value: MACPAC's fiscal 2025 spending / children ever enrolled, times CMS's CHIP spending per enrollee (NHE projections 2025-2034, Table 17). Kentucky and Oregon: fiscal 2024, with the same growth.
Who: 42 CFR 457.310: above the Medicaid limit of the age or of pregnancy, at or below the state's CHIP limit, no Medicaid, no other coverage. Limits: the states' MAGI standards with the five-point disregard."""
import math
from decimal import Decimal as D

from law_tables import FY2025

CMS = {2024: 4236, 2025: 4788, 2026: 5158, 2027: 5361, 2028: 5567, 2029: 5784, 2030: 6005, 2031: 6228, 2032: 6469, 2033: 6720, 2034: 6972}
FY2024 = {"KY": (1735, 16241739), "OR": (15116, 190224895)}
GUIDE = {2025: (15650, 5500), 2026: (15960, 5680)}  # HHS poverty guidelines, 48 states
# infant, 1 to 5, 6 to 18, pregnant: Medicaid; then CHIP: child, pregnant woman, unborn child
LIMITS = {
    "TX": (2.03, 1.49, 1.38, 2.03, 2.06, 0, 2.07), "FL": (2.11, 1.45, 1.38, 1.96, 2.15, 0, 0), "NY": (2.23, 1.54, 1.54, 2.23, 4.05, 0, 2.23), "GA": (2.10, 1.54, 1.38, 2.25, 2.52, 0, 0),
    "PA": (2.20, 1.62, 1.38, 2.20, 3.19, 0, 0), "NJ": (1.99, 1.47, 1.47, 1.99, 3.55, 2.05, 0), "MA": (2.05, 1.55, 1.55, 2.05, 3.05, 0, 2.05), "AL": (1.46, 1.46, 1.46, 1.46, 3.17, 0, 3.17),
    "CO": (1.47, 1.47, 1.47, 2.00, 2.65, 2.65, 2.65), "KS": (1.71, 1.54, 1.38, 1.71, 2.55, 0, 0), "WA": (2.15, 2.15, 2.15, 2.15, 3.17, 0, 2.15), "LA": (2.17, 2.17, 2.17, 1.38, 2.55, 0, 2.14),
    "MO": (2.01, 1.53, 1.53, 2.01, 3.05, 3.05, 3.05), "VA": (1.48, 1.48, 1.48, 1.48, 2.05, 2.05, 2.05), "TN": (2.00, 2.16, 2.16, 2.55, 2.55, 0, 2.55), "IN": (2.13, 1.63, 1.63, 2.13, 2.55, 0, 0),
    "MS": (1.99, 1.48, 1.38, 1.99, 2.14, 0, 0), "UT": (1.44, 1.44, 1.38, 1.44, 2.05, 0, 0), "WV": (1.63, 1.46, 1.38, 1.90, 3.05, 3.05, 0), "MT": (1.48, 1.48, 1.48, 1.62, 2.66, 0, 0),
    "OH": (2.11, 2.11, 2.11, 2.05, 0, 0, 0), "NC": (2.16, 2.16, 2.16, 2.01, 0, 0, 0), "MI": (2.17, 2.17, 2.17, 2.00, 0, 0, 2.00), "OK": (2.10, 2.10, 2.10, 2.10, 0, 0, 2.10), "MD": (3.22, 3.22, 3.22, 2.64, 0, 0, 2.64),
    "CA": (2.66, 2.66, 2.66, 2.13, 0, 0, 3.22), "IL": (3.18, 3.18, 3.18, 2.13, 0, 0, 2.13), "MN": (2.88, 2.80, 2.80, 2.83, 0, 0, 2.83), "RI": (2.66, 2.66, 2.66, 1.95, 0, 2.58, 2.58), "OR": (1.90, 1.38, 1.38, 1.90, 0, 0, 1.90),
    "KY": (2.18, 2.18, 2.18, 2.00, 0, 2.18, 0), "NE": (2.18, 2.18, 2.18, 1.99, 0, 0, 2.02), "ME": (3.05, 3.05, 3.05, 2.14, 0, 0, 2.13),
}
COUNTY_PROGRAM = {"SAN_FRANCISCO_COUNTY_CA", "SAN_MATEO_COUNTY_CA", "SANTA_CLARA_COUNTY_CA"}
COUNTY_VALUE = {2026: 4128, 2027: 4637}


def price(state, year):
    children, dollars, start = (*FY2024[state], 2024) if state in FY2024 else (*FY2025[state], 2025)
    return max(dollars, 0) / children * CMS[year] / CMS[start] if children else 0.0


def ceiling(state, year, size, limit):
    """The year's highest income at this limit: the monthly amount rounded up to a dollar, twelve times. California rounds the monthly guideline up first."""
    first, more = GUIDE[year]
    guide = D(first + more * (size - 1)) / 12
    if state == "CA":
        guide = D(math.ceil(round(guide, 2)))
    return 12 * math.ceil(round(guide * D(str(limit)), 2))


def ratio(year, size, income):
    first, more = GUIDE[year]
    return income / (first + more * (size - 1))


def near_a_limit(state, year, size, income):
    return any(abs(ratio(year, size, income) - x) < 0.02 for x in (*LIMITS[state], 1.38) if x) or (state == "CA" and abs(ratio(year, size, income) - 3.22) < 0.02)


def covered(state, year, size, income, age, pregnant=False, status=True, county=None):
    """'' (no separate CHIP), 'state' (the state's pooled price) or 'county' (California's county program). size: the MAGI household of this person, with the expected child of a pregnant person."""
    infant, young, older, preg, child, woman, unborn = LIMITS[state]
    income = D(str(income))
    under = lambda limit: bool(limit) and income <= ceiling(state, year, size, limit)
    medicaid = max(infant if age == 0 else young if age < 6 else older if age < 19 else 0, preg if pregnant else 0)
    if status and medicaid and under(medicaid):
        return ""
    if age < 19 and status and under(child):
        return "state"
    if age < 19 and status and state == "CA" and county in COUNTY_PROGRAM and under(3.22):
        return "county"
    if pregnant and (status and under(woman) or under(unborn)):
        return "state"
    return ""


def value(state, year, kind):
    if not kind:
        return 0.0
    return float(COUNTY_VALUE[year]) if kind == "county" and year in COUNTY_VALUE else price(state, year)
