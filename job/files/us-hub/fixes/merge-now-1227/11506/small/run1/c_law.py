"""Hand rule for South Carolina's Child Care Scholarship, typed from the state's papers. It doesn't import the model.
Rates: maximum weekly payments, page 3, Level C centers. Fees: the state's fee scales (bands by family size). Manual: 15 hours a week for each child, 25 hours are full time,
only authorized children are paid and charged a fee, the provider's charge up to the child's weekly maximum, 52 / 12 weeks a month, fees at most 2% of income."""
FULL = {"URBAN": [213, 213, 205, 195, 191], "RURAL": [135, 135, 130, 127, 125]}
HALF = {"URBAN": [140, 140, 140, 123, 122], "RURAL": [100, 100, 100, 95, 85]}
SCHOOL = {"URBAN": (165, 88), "RURAL": (110, 75)}
# Upper monthly limits of the $0, $6, $11, $14, $17 and $20 bands, by family size
SCALE = {
    2025: {2: (2555, 2990, 3425, 3860, 4295, 4729), 3: (3228, 3751, 4274, 4797, 5320, 5841), 4: (3900, 4511, 5122, 5733, 6344, 6954), 5: (4573, 5272, 5971, 6670, 7369, 8066), 6: (5245, 6032, 6819, 7606, 8393, 9179)},
    2026: {2: (2644, 3103, 3562, 4021, 4480, 4939), 3: (3331, 3885, 4439, 4993, 5547, 6101), 4: (4019, 4668, 5317, 5966, 6615, 7263), 5: (4706, 5450, 6194, 6938, 7682, 8426), 6: (5394, 6233, 7072, 7911, 8750, 9588)},
    2027: {2: (2705, 3190, 3675, 4160, 4644, 5129), 3: (3415, 3999, 4583, 5167, 5751, 6335), 4: (4125, 4809, 5493, 6176, 6860, 7543), 5: (4835, 5618, 6400, 7183, 7965, 8748), 6: (5545, 6427, 7309, 8191, 9073, 9955)},
}
FEES = (0, 6, 11, 14, 17, 20)
WEEKS = 52 / 12


def month(home, m, hours=None):
    """The aid of one month. hours: other weekly hours for the children, to try a reading of the entries."""
    if any(w < 15 for _, w in home["parents"]):
        return 0.0
    year = home["year"] + (m >= 10)
    income = sum(w for w, _ in home["parents"]) / 12
    size = len(home["parents"]) + len(home["kids"])
    limits = SCALE[year][size]
    if income > limits[-1]:
        return 0.0
    fee = FEES[sum(income > x for x in limits[:-1])]
    waived = home["tanf"] or any(k["protective"] for k in home["kids"])
    paid = number = 0
    for n, k in enumerate(home["kids"]):
        h = k["hours"] if hours is None else hours[n]
        if k["age"] >= 13 or h <= 0 or (h < 15 and not waived):
            continue
        full = h >= 25
        cap = SCHOOL[home["geo"]][not full] if k["age"] >= 5 else (FULL if full else HALF)[home["geo"]][k["age"]]
        paid += min(k["price"], cap) * WEEKS
        number += 1
    copay = 0 if waived else min(fee * WEEKS * number, income * 0.02)
    return max(paid - copay, 0)


def year(home, hours=None):
    return sum(month(home, m, hours) for m in range(1, 13))
