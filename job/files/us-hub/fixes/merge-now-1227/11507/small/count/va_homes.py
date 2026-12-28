"""Made-up Virginia homes with child care: facts, entries, and the lawful payment of each. Nothing here reads the model."""

import random

import va_law as L

R = random.Random(11507202612)
MONTHS = range(1, 13)
DAYS = "va_ccsp_reimbursable_days"


def kid(age, days, hours=8, center=True, at=None, says_at=True, absent=0, says=False, payable=None, entry=None, certified=0, says_certified=False):
    """days: attended; absent: paid absences; says: payable days entered; entry: the entry itself, if it isn't one number for the year; at: the provider's locality if it is another one;
    certified: last month of the certification of a child who is 13; payable: payable days by month."""
    return dict(age=age, days=days, hours=hours, center=center, at=at, says_at=says_at, says=says, entry=entry, certified=certified, says_certified=says_certified, payable=payable or [days + absent] * 12)


def adult(wages=0, hours=40, age=32):
    return dict(wages=wages, hours=hours, age=age)


def home(kind, year, place, adults, kids, note="", support_in=0, support_out=0, enrolled=False, grown=0, tanf=False, bill=1.25, unsure=False, spm=None, by_month=False):
    """bill: what the care costs, as a multiple of the state's rate for the payable days; by_month: payable days entered month by month, not as one number for the year."""
    h = dict(kind=kind, note=note, year=year, place=place, adults=adults, kids=kids, support_in=support_in, support_out=support_out, enrolled=enrolled, grown=grown, tanf=tanf, unsure=unsure)
    people, units, cost = {}, {"main": []}, 0
    for n, a in enumerate(adults):
        p = {"age": a["age"], "weekly_hours_worked_before_lsr": a["hours"], "immigration_status": "CITIZEN"}
        if a["wages"]:
            p["employment_income"] = a["wages"]
        if n == 0 and support_in:
            p["child_support_received"] = support_in
        if n == 0 and support_out:
            p["child_support_expense"] = support_out
        people[f"adult{n}"] = p
        units["main"].append(f"adult{n}")
    for n, k in enumerate(kids):
        p = {"age": k["age"], "immigration_status": "CITIZEN", "childcare_attending_days_per_month": k["days"], "childcare_hours_per_day": k["hours"]}
        if not k["center"]:
            p["va_ccsp_provider_type"] = "FAMILY_DAY_HOME"
        if k["at"] and k["says_at"]:
            p["va_ccsp_provider_county"] = k["at"]
        if k["entry"] is not None:
            p[DAYS] = k["entry"]
        elif k["says"]:
            p[DAYS] = {f"{year}-{m:02d}": k["payable"][m - 1] for m in MONTHS} if by_month else k["payable"][0]
        if k["says_certified"]:
            p["va_ccsp_child_aged_out_during_certification"] = {f"{year}-{m:02d}": m <= k["certified"] for m in MONTHS}
        people[f"kid{n}"] = p
        units["main"].append(f"kid{n}")
        cost += (L.rate(k["at"] or place, k["center"], k["hours"] >= 5, k["age"]) or 60) * sum(k["payable"])
    for n in range(grown):
        people[f"grown{n}"] = {"age": 20, "immigration_status": "CITIZEN", "va_ccsp_family_role": "OUTSIDE_FAMILY", "weekly_hours_worked_before_lsr": 40}
        units[f"grown{n}"] = [f"grown{n}"]
    h["people"], h["units"] = people, units
    h["spm"] = {"spm_unit_pre_subsidy_childcare_expenses": round(cost * bill)}
    if enrolled:
        h["spm"]["va_ccsp_enrolled"] = True
    if tanf:
        h["spm"]["is_tanf_enrolled"] = True
    h["spm"].update(spm or {})
    h["law"] = L.year(h)
    return h


def near_a_limit(year, size, income, place):
    """Within 1% of a step or a limit, by this year's or last year's guideline: such incomes stand among the homes with a name."""
    lines = [L.poverty(y, size) for y in (year, year - 1)]
    steps = [x * line for line in lines for x in (1, 1.5, 1.6, 1.85, 2, 2.5, 3, 3.5)] + [12 * L.median85(year, m, size) for m in (1, 12)]
    return any(abs(income - s) < 0.01 * s for s in steps)


SHARES = (("ordinary", 62), ("payable days for each child", 10), ("payable days for one of several", 7), ("provider elsewhere, entered", 6), ("provider outside Virginia, entered", 3),
          ("grown child outside the family", 5), ("a child of 13, certification entered", 4), ("an older sibling", 3))


def draw(year):
    note = R.choices([s for s, _ in SHARES], [w for _, w in SHARES])[0]
    place = R.choice(list(L.PLACES))
    adults = [adult(hours=R.choice((10, 20, 25, 30, 35, 40, 40, 40, 45)), age=R.randrange(21, 48)) for _ in range(R.choices((1, 2), (65, 35))[0])]
    if R.random() < 0.03:
        adults[-1]["hours"] = R.choice((0, 5, 7))
    count = R.choices((1, 2, 3, 4), (42, 37, 16, 5))[0]
    if note in ("payable days for one of several", "a child of 13, certification entered", "an older sibling"):
        count = max(count, 2)
    kids = []
    for _ in range(count):
        kids.append(kid(R.choice((0, 0, 1, 1.5, 2, 2, 3, 3, 4, 4, 5, 6, 7, 8, 9, 10, 11, 12)), R.choices((0, 4, 8, 10, 12, 15, 18, 20, 21, 22), (3, 3, 6, 9, 11, 13, 14, 23, 11, 7))[0], R.choice((3, 4, 4, 5, 6, 8, 8, 9, 10)), R.random() < 0.7))
    if note == "payable days for each child":
        for k in kids:
            k["says"], k["payable"] = True, [k["days"] + R.choice((0, 1, 2, 3))] * 12
    if note == "payable days for one of several":
        kids[0]["says"], kids[0]["payable"] = True, [kids[0]["days"] + R.choice((0, 1, 2, 3))] * 12
    if note == "provider elsewhere, entered":
        kids[0]["at"] = R.choice([p for p in L.PLACES if p != place])
    if note == "provider outside Virginia, entered":
        kids[0]["at"] = R.choice(("MONTGOMERY_COUNTY_MD", "DISTRICT_OF_COLUMBIA_DC"))
    if note == "a child of 13, certification entered":
        kids[0].update(age=13, certified=R.randrange(1, 13), says_certified=True)
    if note == "an older sibling":
        kids[0].update(age=R.choice((14, 15, 16)))
    size = len(adults) + count
    while True:
        share = R.choices((0, R.uniform(0.1, 0.99), R.uniform(1.01, 2), R.uniform(2, 3.6)), (13, 40, 35, 12))[0]
        wages = round(share * L.poverty(year, size) / 100) * 100
        support_in = R.choice((1200, 2400, 3600)) if R.random() < 0.1 else 0
        support_out = R.choice((1800, 3600, 6000)) if R.random() < 0.07 else 0
        if not near_a_limit(year, size, wages + support_in - support_out, place):
            break
    split = 1 if len(adults) == 1 else R.choice((1, 1, 0.5, 0.7))
    adults[0]["wages"] = round(wages * split)
    if len(adults) == 2:
        adults[1]["wages"] = wages - adults[0]["wages"]
    low = note == "ordinary" and R.random() < 0.06
    return home("random", year, place, adults, kids, "bill below the state's rate" if low else note, support_in, support_out, R.random() < 0.25, int(note == "grown child outside the family"),
                bill=R.uniform(0.6, 0.95) if low else R.uniform(1.0, 1.5) + 0.001, unsure=low, by_month=R.random() < 0.5)


def named():
    out = []
    add = lambda name, *a, **k: out.append(home(name, *a, **k))  # noqa: E731
    acc, one = "ACCOMACK_COUNTY_VA", [adult()]
    two = lambda **k: [kid(8, 10, **k), kid(6, 8)]  # noqa: E731
    add("two children, 10 and 8 days, nothing entered", 2024, acc, one, two())
    add("same, payable days 10 entered for the first child only", 2024, acc, one, two(says=True))
    add("same, payable days 10 entered for the first child only, month by month", 2024, acc, one, two(says=True), by_month=True)
    add("same, payable days 12 and 9 month by month", 2024, acc, one, [kid(8, 10, absent=2, says=True), kid(6, 8, absent=1, says=True)], by_month=True)
    add("same, payable days 12 and 9 for the year", 2024, acc, one, [kid(8, 10, absent=2, says=True), kid(6, 8, absent=1, says=True)])
    add("same, 12 for the first child only", 2024, acc, one, two(absent=2, says=True))
    add("same, 0 entered for the first child", 2024, acc, one, [kid(8, 10, payable=[0] * 12, says=True), kid(6, 8)])
    add("same, -1 entered for both", 2024, acc, one, [kid(8, 10, entry=-1), kid(6, 8, entry=-1)])
    add("one child, 18 days, 20 entered for January only", 2024, acc, one, [kid(8, 18, payable=[20] + [18] * 11, entry={"2024-01": 20})])
    add("one child, 18 days, 20 entered for each month", 2024, acc, one, [kid(8, 18, absent=2, entry={f"2024-{m:02d}": 20 for m in MONTHS})])
    add("one child, 18 days, 20 entered for every other month", 2024, acc, one, [kid(8, 18, payable=[20 if m % 2 else 18 for m in MONTHS], entry={f"2024-{m:02d}": 20 for m in MONTHS if m % 2})])
    add("the 5,040 home: wages 24,500, a child of 5, a grown child outside the family", 2024, acc, [adult(24_500)], [kid(5, 16)], grown=1)
    add("wages 24,500 and a child of 5, nobody else at home", 2024, acc, [adult(24_500)], [kid(5, 16)])
    thirteen = lambda **k: [kid(13, 10, certified=11, **k), kid(7, 8)]  # noqa: E731
    add("sibling aged 13, certified through November, entered", 2024, acc, one, thirteen(says_certified=True))
    add("sibling aged 13, certified through November, not entered", 2024, acc, one, thirteen(), unsure=True)
    add("sibling aged 13 without a certification", 2024, acc, one, [kid(13, 10), kid(7, 8)])
    fairfax = lambda says: [kid(3, 10, at="FAIRFAX_COUNTY_VA", says_at=says)]  # noqa: E731
    add("Arlington family, Fairfax center, 10 days, age 3, entered", 2024, "ARLINGTON_COUNTY_VA", one, fairfax(True))
    add("Arlington family, Fairfax center, 10 days, age 3, not entered", 2024, "ARLINGTON_COUNTY_VA", one, fairfax(False), unsure=True)
    add("Arlington family, center at home, 16 days, age 3", 2024, "ARLINGTON_COUNTY_VA", one, [kid(3, 16)])
    add("Virginia center 8 days, Maryland 10 days, 14,400", 2026, acc, [adult(14_400)], [kid(8, 10, at="MONTGOMERY_COUNTY_MD"), kid(7, 8)])
    add("child support above wages, 23 days", 2026, acc, [adult(1_200)], [kid(8, 23)], support_out=2_400)
    add("two children, 14,400, 10 days each", 2026, acc, [adult(14_400)], [kid(8, 10), kid(6, 10)])
    add("the same as TANF recipients", 2026, acc, [adult(14_400)], [kid(8, 10), kid(6, 10)], tanf=True)
    for n in (1, 2, 3, 4):
        add(f"{n} children of 7, 12 days, 14,400", 2026, acc, [adult(14_400)], [kid(7, 12) for _ in range(n)])
    for name, days in (("0", 0), ("half a day", 0.5), ("1 day", 1)):
        add(f"payable days {name}, attended 0, income 30,000", 2026, acc, [adult(30_000)], [kid(8, 0, payable=[days] * 12, says=True)], spm={"spm_unit_pre_subsidy_childcare_expenses": 6_000})
        add(f"payable days {name}, attended 0, income 14,400", 2026, acc, [adult(14_400)], [kid(8, 0, payable=[days] * 12, says=True)], spm={"spm_unit_pre_subsidy_childcare_expenses": 6_000})
    for y in (2025, 2026):
        for x in (1.0, 1.5):
            for cents in (-0.12, 0, 0.12):
                add(f"income {x:.0%} of poverty {'at the line' if not cents else 'a cent a month below' if cents < 0 else 'a cent a month above'}, two people", y, "FAIRFAX_COUNTY_VA", [adult(round(x * L.poverty(y, 2) + cents, 2))], [kid(8, 20)])
    for cents, name in ((0, "no income"), (0.12, "income of a cent a month"), (1_200, "income of 100 a month (5% cap)")):
        add(name + ", three children", 2026, acc, [adult(cents)], [kid(7, 12) for _ in range(3)])
    for age in (12, 13):
        add(f"one child of {age}, 12 days", 2026, acc, one, [kid(age, 12)])
    for hours in (4.99, 5, 5.01):
        add(f"{hours} hours a day, Loudoun, age 8, 10 days", 2026, "LOUDOUN_COUNTY_VA", one, [kid(8, 10, hours=hours)])
    return out


def neighbours(year):
    """Five other households, each of another kind."""
    child = lambda **k: [kid(8, 15, **k)]  # noqa: E731
    return [
        home("payable days entered for each month", year, "ACCOMACK_COUNTY_VA", [adult(14_400)], child(absent=2, says=True), by_month=True),
        home("payable days entered for the year", year, "RICHMOND_CITY_VA", [adult(14_400)], child(absent=1, says=True)),
        home("nothing entered", year, "NORFOLK_CITY_VA", [adult(30_000)], child()),
        home("payable days for January, provider and certification entered", year, "ARLINGTON_COUNTY_VA", [adult(12_000)], [kid(8, 15, entry={f"{year}-01": 18}, at="FAIRFAX_COUNTY_VA"), kid(13, 9, certified=3, says_certified=True)]),
        {**home("a Maryland family", year, "ACCOMACK_COUNTY_VA", [adult(20_000)], child()), "place": "MONTGOMERY_COUNTY_MD", "state": "MD"},
    ]


def all_homes():
    homes = named() + [draw(2025 + n % 2) for n in range(800)]
    for i, h in enumerate(homes):
        h["id"] = i
    return homes


if __name__ == "__main__":
    import collections

    H = all_homes()
    print(len(H), collections.Counter((h["note"], h["law"] > 0) for h in H if h["kind"] == "random"))
    for h in H:
        if h["kind"] != "random":
            print(f"{h['law']:>10,.2f} {h['year']} {h['kind']}")
