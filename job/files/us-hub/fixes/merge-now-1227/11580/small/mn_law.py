"""Maine cash aid by hand, month by month, from the facts of a home. Reads no model.

Sources: the charts in Rule 125A, page 2, and Rule 127A, pages 4 and 5; Rule 118A, PDF pages 55 and 85 (who is a dependent child, who keeps the home), 88 (who may stay out),
100 and 101 (what counts), 108 and 109 (one-time payments); 22 M.R.S. 3762(3)(B)(7-D) and (8).
Grant = the lower of the maximum and the need less countable income, none in a month with more than $10,000 of assets. $108 and half of the rest of each earner's wages don't count.
Left out, as in the model: the higher earnings disregard of the first six months of a job, the housing allowance and rounding down to whole dollars.
"""

# from the month on: {people: (need, most)}, adult included
CHART = [
    ((2022, 10), {2: (597, 497), 3: (800, 665), 4: (1006, 837), 5: (1209, 1004), 6: (1414, 1174)}),
    ((2023, 10), {2: (640, 540), 3: (858, 723), 4: (1079, 910), 5: (1297, 1092), 6: (1516, 1276)}),
    ((2024, 10), {2: (769, 669), 3: (1030, 895), 4: (1296, 1127), 5: (1557, 1352), 6: (1820, 1580)}),
    ((2025, 10), {2: (786, 686), 3: (1052, 917), 4: (1324, 1155), 5: (1591, 1386), 6: (1860, 1620)}),
    ((2026, 10), {2: (805, 705), 3: (1078, 943), 4: (1356, 1187), 5: (1630, 1425), 6: (1905, 1665)}),
]


def gifts_left_out(gifts, reading):
    """gifts: 14 months, November and December before the year first. Returns 12 amounts that are left out, by one of three readings of the $150 in three months."""
    out = [0.0] * 14
    for i, gift in enumerate(gifts):
        if reading == "all":  # every gift of the two months before uses up the $150
            left = 150 - sum(gifts[max(i - 2, 0):i])
        elif reading == "kept":  # only what was left out in the two months before uses it up
            left = 150 - sum(out[max(i - 2, 0):i])
        else:  # nothing is left out once the three months hold more than $150
            left = gift if round(sum(gifts[max(i - 2, 0): i + 1]), 2) <= 150 else 0
        out[i] = max(min(gift, left), 0)
    return out[2:]


def year(facts, reading="all"):
    """facts: year, people (in the unit by law), wages (a month, one entry for each earner whose wages count), social_security (a month), compensation (12 amounts that count),
    gifts (14 amounts), bank, lump ({month: amount})."""
    total, left_out = 0.0, gifts_left_out(facts["gifts"], reading)
    earned = sum(max(w - 108, 0) / 2 for w in facts["wages"])
    for m in range(1, 13):
        need, most = [c for c in CHART if c[0] <= (facts["year"], m)][-1][1][facts["people"]]
        if round(facts["bank"] + facts["lump"].get(m, 0), 2) > 10000:
            continue
        counted = earned + facts["social_security"] + facts["compensation"][m - 1] + facts["gifts"][m + 1] - left_out[m - 1]
        total += max(min(need - counted, most), 0)
    return round(total, 2)
