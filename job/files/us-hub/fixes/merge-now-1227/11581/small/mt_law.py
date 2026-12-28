"""Maine cash aid by hand, month by month, from the facts of a home. Written from 22 M.R.S. 3762(3), Rule 118A chapters II and III and the charts of Rules 120A, 125A and 127A.

Assumptions: the unit is the parents and the children who count; $108 and half of the rest of each earner's wages are left out; a pregnant person without a child gets the
one-person grant while the due date is 0 to `days` days after the first of the month (or after the day of receipt in its own month); property that is rented out or for sale is left out.
"""

import datetime

# from the month: {people: (need, most)}, adult included; and children only
CHART = [
    ((2024, 10), {1: (489, 425), 2: (769, 669), 3: (1030, 895), 4: (1296, 1127), 5: (1557, 1352)}, {1: (290, 254), 2: (553, 483), 3: (817, 712)}),
    ((2025, 10), {1: (500, 436), 2: (786, 686), 3: (1052, 917), 4: (1324, 1155), 5: (1591, 1386)}, {1: (296, 260), 2: (565, 495), 3: (835, 730)}),
    ((2026, 10), {1: (512, 448), 2: (805, 705), 3: (1078, 943), 4: (1356, 1187), 5: (1630, 1425)}, {1: (303, 267), 2: (579, 509), 3: (855, 750)}),
]


def counts_as_child(kid):
    return kid["age"] < 18 or (kid["age"] <= 21 and kid.get("pupil") and kid.get("full"))


def receipt_day(adult, year, month):
    entered = adult.get("receipt") or {}
    day = entered.get(f"{year}-{month:02d}", entered.get(str(year)))
    first = datetime.date(year, month, 1)
    day = datetime.date.fromisoformat(day) if day else first
    return day if (day.year, day.month) == (year, month) else first


def year(home, days):
    y, adults, total = home["year"], home["adults"], 0
    # a child lives with a relative (chapter II, E(1)), and an ineligible noncitizen isn't in the paid group (F(1)(c))
    kids = [k for k in home["kids"] if counts_as_child(k) and k.get("legal", True)] if home["relation"] == "parent" else []
    legal = [a for a in adults if a.get("legal", True)]
    # a pregnant pupil who is nobody's child there gets the grant for a pregnancy
    carriers = legal + [k for k in home["kids"] if k.get("legal", True)]
    property_counts = home["equity"] if home["property_kind"] == "idle" else 0
    if round(home["cash"] + property_counts, 2) > 10000:
        return 0
    counted = sum(max(a.get("wages", 0) / 12 - 108, 0) / 2 + a.get("rent", 0) / 12 for a in adults)
    for month in range(1, 13):
        _, adult_chart, child_chart = [c for c in CHART if c[0] <= (y, month)][-1]
        if kids and legal:
            need, most = adult_chart[len(legal) + len(kids)]
        elif kids:
            need, most = child_chart[len(kids)]
        elif any(a.get("due") and 0 <= (a["due"] - receipt_day(a, y, month)).days <= days for a in carriers):
            need, most = adult_chart[1]
        else:
            continue
        if counted <= need:
            total += min(need - counted, most)
    return round(total, 2)
