"""South Dakota TANF by hand, month by month, from the facts of a home. Written from ARSD 67:10:01:01(5), 01:05, 03:02(9), 03:03(4) to (6), 03:05, 05:01(5), 05:02 and the
payment tables of July 2023, August 2025 and July 2026. Nothing here reads the model.

Assumptions: the rule's condition on a parent's death, absence, incapacity or unemployment is met; the month of a birthday counts with the new age; trust interest comes evenly.
"""

# from the month: units with a parent, living on their own / in shared living, by size; and children without a parent
TABLES = [
    ((2023, 7), (512, 627, 701, 775, 848, 922, 996), (317, 432, 507, 581, 654, 728, 800), (432, 507, 581, 654, 728)),
    ((2025, 8), (461, 564, 631, 698, 763, 830, 896), (285, 389, 456, 523, 589, 655, 720), (389, 456, 523, 589, 655)),
    ((2026, 7), (491, 601, 672, 743, 812, 884, 954), (304, 414, 486, 557, 627, 697, 767), (414, 486, 557, 627, 697)),
]
CHILDREN_AUGUST_2025 = (432, 507, 581, 654, 728)  # the children's table of 2025 took effect on August 4, so August still has the one before


def age_in(kid, month):
    return kid["age0"] + (1 if kid["born"] and month >= kid["born"] else 0)


def months(home):
    """The grant of each month before rounding, and as paid (whole dollars, nothing below $10)."""
    y, exact, paid = home["year"], [], []
    for m in range(1, 13):
        _, alone, shared, children = [t for t in TABLES if t[0] <= (y, m)][-1]
        if (y, m) == (2025, 8):
            children = CHILDREN_AUGUST_2025
        due = 0.0
        ages = [age_in(k, m) for k in home["kids"]]
        dependent = [a < 18 or (a == 18 and k["pupil"][m - 1]) for a, k in zip(ages, home["kids"])]
        n = sum(dependent)
        if n and (home["cash"] <= 2000 or home["who"] == "grandmother"):  # her own savings aren't the unit's
            earners = [k["wages"] for k, d, a in zip(home["kids"], dependent, ages) if d and not (k["pupil"][m - 1] if a == 18 else k["half"])]
            if home["who"] == "grandmother":
                standard, income = children[n - 1], 0
            else:
                grown = any(a >= 18 and not d for a, d in zip(ages, dependent))
                standard = (shared if grown else alone)[n + len(home["adults"]) - 1]
                earners += [a["wages"] for a in home["adults"]]
                income = home["trust"] / 12
            income += sum(max(w - 90, 0) * 0.8 for w in earners) + home["support"]
            due = max(standard - income, 0)
        exact.append(due)
        whole = int(due + 1e-6)
        paid.append(whole if whole >= 10 else 0)
    return exact, paid


def year(home):
    exact, paid = months(home)
    return round(sum(exact), 2), sum(paid)
