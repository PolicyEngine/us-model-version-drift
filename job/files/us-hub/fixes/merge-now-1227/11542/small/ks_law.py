"""Kansas child care help by hand: KEESM 2820, 2835, 4410, 7122.1 and appendix F-1. Nothing here reads the model.

An adult is a dict: case (on the case by section 4410), rate and job_hours (a week), weeks, gross, cost, biz_hours, disabled (a documented condition), pupil (18 or 19, finishing high school),
plan (an approved study plan). Aid goes on for the twelve months of the eligibility period once the case qualifies."""
import math

MINIMUM = 7.25
GUIDELINE = {2024: (15060, 5380), 2025: (15650, 5500), 2026: (15960, 5680)}
STEPS = (1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.85)
nearest = lambda x: math.floor(x + 0.5 + 1e-9)


def schedule(year, month):
    """The guideline year behind the fee table: new in April until 2025, in May 2026."""
    return (2024 if month < 4 else 2025) if year == 2025 else (2025 if month < 5 else 2026)


def share(year, month, size, income):
    """The family's monthly fee for a yearly income."""
    first, more = GUIDELINE[schedule(year, month)]
    base = (first + more * (size - 1)) / 12
    cents, step = nearest(income / 12 * 100), None
    for s in STEPS:
        if cents > nearest(base * s) * 100:
            step = s
    if step is None:
        return 0
    rate = 0.05 if step == 1.85 and (year, month) >= (2026, 5) else 0.03
    return nearest(rate * (nearest(base * step) + 0.01))


def wages(a):
    return round(a["rate"] * a["job_hours"] * a["weeks"], 2)


def business(a):
    """Gross less a quarter or the higher actual costs; a loss counts as nothing."""
    return max(a["gross"] - max(a["gross"] * 0.25, a["cost"]), 0)


def works(a, least=20):
    """A job, a business, or both together: enough hours, and the minimum wage for them."""
    w, b = wages(a), business(a)
    return any(h >= least and round(e * 100) >= round(h * a["weeks"] * MINIMUM * 100) for h, e in ((a["job_hours"], w), (a["biz_hours"], b), (a["job_hours"] + a["biz_hours"], w + b)))


def qualifies(adults, tanf=False):
    case = [a for a in adults if a["case"]]
    if tanf:
        return True
    if any(a["pupil"] for a in case):  # teen parent at high school: no work hours for anybody
        return True
    ok = [works(a) or (a["plan"] and works(a, 15)) for a in case]
    return any(ok) and all(o or a["disabled"] for o, a in zip(ok, case))


def aid(year, adults, children, bill, tanf=False):
    if not qualifies(adults, tanf):
        return 0
    case = [a for a in adults if a["case"]]
    income = sum(wages(a) + business(a) for a in case)
    return round(sum(max(bill - (0 if tanf else share(year, m, len(case) + children, income)), 0) for m in range(1, 13)), 2)
