"""Connecticut Care 4 Kids by hand, from the facts of a home: Care 4 Kids policies 17b-749-13(a) (each eligible child: the lower of the weekly rate and the provider's charge, 4.3 weeks
a month), the center rates of July 2024 and July 2025, the fee scale of C4K-POL-24-02. Nothing here reads the model.

17b-749-04(e)(5) and -13(b): no care for hours that a second parent at home can cover; C4K-POL-16-02: the certified hours stay until the next determination.

Taken as given: the state median of January for the whole year, everybody at home counts as family, one parent at least works, a yearly charge is twelve equal months, the supplement of
25% for a disabled child is approved (the model's default)."""

REGIONS = ("NEW_LONDON_COUNTY_CT", "HARTFORD_COUNTY_CT", "FAIRFIELD_COUNTY_CT")
# level: region: (under 3, 3 to 5, 6 and older), from July 2024 and from July 2025
RATES = {
    2024: {
        "plus": ((382, 305, 214), (504, 335, 236), (627, 403, 283)),
        "full": ((284, 228, 160), (376, 250, 176), (468, 301, 212)),
        "half": ((193, 155, 103), (255, 170, 117), (317, 204, 139)),
        "quarter": ((98, 78, 54), (128, 85, 60), (159, 102, 71)),
    },
    2025: {
        "plus": ((424, 339, 238), (559, 372, 262), (696, 447, 314)),
        "full": ((315, 253, 178), (417, 278, 195), (519, 334, 235)),
        "half": ((214, 172, 114), (283, 189, 130), (352, 226, 154)),
        "quarter": ((109, 87, 60), (142, 94, 67), (176, 113, 79)),
    },
}
MEDIAN = {2025: 145_853, 2026: 153_091}  # four people


def level(hours):
    return "quarter" if hours <= 15 else "half" if hours <= 34 else "full" if hours <= 50 else "plus"


def cap(age, hours, county, year, month):
    """The most that the state pays a month for a child of this age and these hours."""
    table = RATES[2024 if (year, month) < (2025, 7) else 2025]
    return 4.3 * table[level(hours)][REGIONS.index(county)][0 if age < 3 else 1 if age < 6 else 2]


def fee(pay, size, year):
    median = MEDIAN[year] * (0.52 + 0.16 * (min(size, 6) - 1) + 0.03 * max(size - 6, 0))
    share = pay / median
    return pay / 12 * (0 if share < 0.2 else 0.03 if share < 0.4 else 0.05 if share < 0.6 else 0.07)


def able(kid):
    return kid["age"] < (19 if kid["disabled"] else 13)


def hours_left(kid, month):
    """The hours of care that a second parent leaves uncovered in this month."""
    if kid["cover"] is None or (kid["keep"] and kid["keep"][month - 1]):
        return kid["hours"]
    return max(kid["hours"] - kid["cover"][month - 1], 0)


def year_total(home):
    total = 0
    for month in range(1, 13):
        cost = 0
        for k in home["kids"]:
            hours = hours_left(k, month)
            if able(k) and hours:
                cost += min(cap(k["age"], hours, home["county"], home["year"], month) * (1.25 if k["disabled"] else 1), k["cost"])
        total += max(cost - fee(home["pay"], len(home["people"]), home["year"]), 0)
    return round(total, 2)
