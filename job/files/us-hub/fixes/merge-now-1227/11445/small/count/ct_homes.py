"""Made-up Connecticut homes with child care: the facts (each child's real monthly cost and hours) and, apart from them, what the family enters. Nothing here reads the model."""
import random

import ct_law as L

R = random.Random(11445)
CHARGE, TOTAL, HOURS = "pre_subsidy_childcare_expenses", "spm_unit_pre_subsidy_childcare_expenses", "childcare_hours_per_week"
COVERED, FULL, KEEP = "ct_c4k_second_parent_available_hours_per_week", "ct_c4k_has_available_second_parent", "ct_c4k_preserve_certified_care"


def kid(age, hours, cost, entry="cost", hours_entered=True, disabled=False, parent=False, cover=None, keep=None, second=None):
    """cost: the provider's charge a month; entry: the monthly charge entered for the child, 'cost' for the real one, None if left out.
    cover: the hours a week that a second parent can really cover, for each month; keep: the months with certified hours; second: what is entered about them, a value for the year or {month: value}."""
    return dict(age=age, hours=hours, cost=cost, entry=cost if entry == "cost" else entry, hours_entered=hours_entered, disabled=disabled, parent=parent, cover=cover, keep=keep, second=second or {})


def home(kind, kids, total=None, pay=12_000, adults=(30,), year=2026, county=L.REGIONS[0], on_adult=None, note="", tells=True, earners=None):
    """total: the yearly family total entered, 'sum' for the real one. on_adult: a monthly charge entered for the first adult."""
    people = {}
    for n, age in enumerate(adults):
        people[f"adult{n}"] = {"age": age, "employment_income": pay / (earners or len(adults)) if n < (earners or len(adults)) else 0}
    if on_adult is not None:
        people["adult0"][CHARGE] = 12 * on_adult
    for n, k in enumerate(kids):
        p = {"age": k["age"], "is_tax_unit_dependent": True}
        if k["entry"] is not None:
            p[CHARGE] = round(12 * k["entry"], 2)
        if k["hours_entered"] and k["hours"]:
            p[HOURS] = k["hours"]
        if k["disabled"]:
            p["is_disabled"] = True
        if k["parent"]:
            p["own_children_in_household"] = 1
        for name, value in k["second"].items():
            p[name] = {f"{year}-{m:02d}": v for m, v in value.items()} if isinstance(value, dict) else value
        people[f"kid{n}"] = p
    total = round(12 * sum(k["cost"] for k in kids), 2) if total == "sum" else total
    h = dict(kind=kind, note=note, tells=tells, year=year, county=county, pay=pay, kids=kids, total=total, on_adult=on_adult, people=people, spm={TOTAL: total} if total else {})
    h["law"] = L.year_total(h)
    return h


def named():
    out = lambda cost, **k: kid(4, 40, cost, entry=None, **k)  # noqa: E731  a child of 4 whose charge is left out
    older = lambda cost, age=14, **k: kid(age, 10, cost, hours_entered=False, **k)  # noqa: E731
    c = L.cap(4, 40, L.REGIONS[0], 2026, 1)
    yield home("free care 0, older child's 4,800 without hours, no total", [kid(4, 40, 0), older(400)])
    yield home("the same, the 0 left out", [out(0), older(400)])
    yield home("the same, left out, total 4,800", [out(0), older(400)], "sum")
    yield home("left out, older child's 4,800, total 14,400", [out(800), older(400)], "sum")
    yield home("the same with 0 typed for the unknown charge", [kid(4, 40, 800, entry=0), older(400)], "sum", tells=False)
    yield home("the same with a disabled child of 19", [out(800), older(400, 19, disabled=True)], "sum")
    yield home("the same with a disabled child of 18", [out(800), older(400, 18, disabled=True)], "sum")
    for age in (12, 13, 17):
        yield home(f"older child is {age}, no hours, total 14,400", [out(800), older(400, age)], "sum")
    yield home("three children, 300 entered, the others cost 700 each, total 20,400", [kid(4, 40, 300), kid(5, 40, 700, entry=None), kid(8, 20, 700, entry=None)], "sum", tells=False)
    yield home("three children, 300 entered, the others cost 1,000 and 400, total 20,400", [kid(4, 40, 300), kid(5, 40, 1000, entry=None), kid(8, 20, 400, entry=None)], "sum", tells=False)
    yield home("two preschoolers, 400 entered, 0 typed for 700, total 13,200", [kid(4, 40, 400), kid(4, 40, 700, entry=0)], "sum", tells=False)
    yield home("two preschoolers, 400 and free care, total 4,800", [kid(4, 40, 400), kid(4, 40, 0)], "sum")
    yield home("two preschoolers, 400 and 500, total 13,200", [kid(4, 40, 400), kid(4, 40, 500)], 13_200)
    yield home("three preschoolers, 400, free care, one left out, total 13,200", [kid(4, 40, 400), kid(4, 40, 0), out(700)], "sum")
    yield home("36,000, child of 4 for 21,600, child of 8 for 2,400, all entered", [kid(4, 40, 1800), kid(8, 20, 200)], "sum", 36_000)
    yield home("the same, only the total", [out(1800), kid(8, 20, 200, entry=None)], "sum", 36_000, tells=False)
    yield home("36,000, child of 4 for 9,600, child of 14 for 2,400 with hours, only the total", [out(800), kid(14, 10, 200, entry=None)], "sum", 36_000, tells=False)
    yield home("36,000, two preschoolers for 12,000 each, 0 typed for one, total 24,000", [kid(4, 40, 1000), kid(4, 40, 1000, entry=0)], "sum", 36_000, tells=False)
    yield home("36,000, one child of 4, total 15,600", [out(1300)], "sum", 36_000)
    yield home("24,000, one child of 4 for 6,000, no total", [kid(4, 40, 500)], None, 24_000)
    yield home("54,000, couple, child of 4 for 21,600, child of 1 for 10,800, all entered", [kid(4, 40, 1800), kid(1, 40, 900)], "sum", 54_000, (30, 31))
    yield home("the charge entered for the parent, total 12,000", [out(1000)], "sum", on_adult=1000)
    yield home("the charge entered for the parent, no total", [out(1000)], on_adult=1000)
    yield home("the charge entered for the baby's mother of 17 at her mother's home, no total", [kid(17, 0, 0, entry=400, parent=True), kid(1, 40, 400, entry=None)], adults=(50,))
    yield home("the same, total 4,800", [kid(17, 0, 0, entry=400, parent=True), kid(1, 40, 400, entry=None)], "sum", adults=(50,))
    couple = dict(adults=(30, 30))
    child = lambda cover, second, cost=1300, **k: kid(4, 40, cost, entry=None, cover=cover, second=second, **k)  # noqa: E731
    months = lambda d: [d.get(m, 0) for m in range(1, 13)]  # noqa: E731
    for d in ({1: 20}, {1: 40}, {1: 20, 3: 40}):
        yield home(f"covered hours entered for {len(d)} month(s) {d}, total 15,600", [child(months(d), {COVERED: d})], "sum", **couple)
    yield home("the second parent can give all care in January, entered with the yes/no entry", [child(months({1: 40}), {FULL: {1: True}})], "sum", **couple)
    yield home("the second parent can give all care all year, certified hours kept in January", [child([40] * 12, {FULL: True, KEEP: {1: True}}, keep=[True] + [False] * 11)], "sum", **couple)
    yield home("the second parent covers 25 of 40 hours all year", [child([25] * 12, {COVERED: 25})], "sum", **couple)
    yield home("the run's first kind: free care 0, older child's 12,000 without hours, no total", [kid(4, 40, 0), older(1000)])
    yield home("the same, the 0 left out (run)", [out(0), older(1000)])
    yield home("the same, the younger child costs 1,200", [kid(4, 40, 100), older(1000)])
    for age in (17, 18, 19):
        yield home(f"the run's second kind: disabled child of {age} for 12,000 whom the second parent can care for, free care for the child of 4", [kid(age, 40, 1000, disabled=True, cover=[40] * 12, second={FULL: True}), kid(4, 40, 0)], earners=1, **couple)
    yield home("the run's sixth kind: 3,600 entered, 9,600 and 2,400 (age 14, 10 hours) left out, total 15,600", [kid(4, 40, 300), kid(5, 40, 800, entry=None), kid(14, 10, 200, entry=None)], "sum", tells=False)
    # The run's fourth to sixth kinds with other splits of the same entries, and hours left out for one child.
    for a, b in ((1000, 0), (800, 200), (750, 250), (500, 500)):
        yield home(f"36,000, child of 4 for {a} a month, child of 14 for {b} at 10 hours, only the total of 12,000", [kid(4, 40, a, entry=None), kid(14, 10, b, entry=None)], "sum", 36_000, tells=False)
    for a, b in ((1670, 570), (1120, 1120)):
        yield home(f"child of 2 for {a} a month, child of 16 for {b} at 10 hours, only the total of 26,880", [kid(2, 40, a, entry=None), kid(16, 10, b, entry=None)], "sum", tells=False)
    yield home("3,600 entered, 6,000 and 6,000 (age 14, 10 hours) left out, total 15,600", [kid(4, 40, 300), kid(5, 40, 500, entry=None), kid(14, 10, 500, entry=None)], "sum", tells=False)
    yield home("child of 4 for 500 a month, hours left out, child of 14 for 100 at 10 hours, only the total", [kid(4, 40, 500, entry=None, hours_entered=False), kid(14, 10, 100, entry=None)], "sum", tells=False)
    yield home("child of 4 for 100 a month, hours left out, child of 14 for 100 at 10 hours, only the total", [kid(4, 40, 100, entry=None, hours_entered=False), kid(14, 10, 100, entry=None)], "sum", tells=False)
    for h in (4, 5, 6, 23, 24, 25, 39, 40):
        yield home(f"limit: the second parent covers {h} of 40 hours all year", [child([h] * 12, {COVERED: h})], "sum", **couple)
    for age in (12, 13):
        yield home(f"limit: child of {age}, 20 hours, 400 a month, beside free care for a child of 4, no total", [kid(age, 20, 400), kid(4, 40, 0)])
    for cents in (-1, 0, 1):
        yield home(f"limit: older child's 400 without hours, the rest at the rate {cents:+d} cent a month", [out(round(c + cents / 100, 2)), older(400)], "sum")
        yield home(f"limit: 400 entered and a 0, total {cents:+d} cent a month", [kid(4, 40, 400 + min(cents, 0) / 100, entry=400), kid(4, 40, max(cents, 0) / 100, entry=0)], round(4800 + cents * 0.12, 2))
        yield home(f"limit: both charges entered, the first at the rate {cents:+d} cent a month", [kid(4, 40, round(c + cents / 100, 2)), kid(5, 40, 400)], "sum")


def draw_kid(older, county, year, flat=False):
    if older:
        hours = R.choice([5, 8, 10, 12, 15, 20])
        return kid(R.randrange(13, 18), hours, 5 * round(hours * 4.3 * R.uniform(5, 12) / 5))
    age = R.randrange(0, 13)
    hours = R.choice([25, 30, 40, 40, 40, 45, 50] if age < 5 else [10, 12, 15, 20, 20, 25, 40])
    usual = 850 if flat else L.cap(age, hours, county, year, 1) * 1.1
    return kid(age, hours, 5 * max(round(usual * R.lognormvariate(0, 0.35) / 5), 4))


def drawn(kind, forced=None, flat=False):
    year, county = R.choice([2025, 2026]), R.choice([L.REGIONS[0], L.REGIONS[1], L.REGIONS[1], L.REGIONS[2]])
    n = 3 if forced else R.choices([1, 2, 3], [35, 42, 23])[0]
    has_older = not forced and n > 1 and R.random() < 0.2
    kids = [draw_kid(has_older and i == n - 1, county, year, flat) for i in range(n)]
    if not forced:
        if has_older and R.random() < 0.4:
            kids[-1].update(hours=0, cost=0, entry=None)  # a teenager who isn't in care
        for k in kids[1:]:
            if L.able(k) and R.random() < 0.1:
                k.update(cost=0, entry=0)  # free care, by a relative or in a public program
            elif L.able(k) and R.random() < 0.07:
                k.update(hours=0, cost=0, entry=None)  # no care at all
    care = [k for k in kids if k["hours"]]
    pattern = forced or R.choices(["total", "all and total", "all", "some and total", "0 for unknown", "some"], [60, 13, 13, 7, 3, 4])[0]
    if len(care) < 2 and pattern in ("some and total", "0 for unknown", "some"):
        pattern = R.choice(["total", "all and total", "all"])
    if pattern == "total":
        for k in kids:
            k["entry"] = None
    elif pattern == "first of three and total":
        for k in kids[1:]:
            k["entry"] = None
    elif pattern in ("some and total", "0 for unknown", "some"):
        payers = [k for k in care if k["cost"]]
        gone = R.sample(payers, R.randrange(1, max(len(payers), 2)))
        for k in gone:
            k["entry"] = 0 if pattern == "0 for unknown" else None
    hours = "all hours"
    if R.random() < 0.1:
        hours = "no hours"
    elif any(not L.able(k) and k["hours"] for k in kids) and R.random() < 0.5:
        hours = "older child's hours left out"
    for k in kids:
        k["hours_entered"] = hours == "all hours" or hours != "no hours" and L.able(k)
    unknown = [k for k in care if k["entry"] is None or (pattern == "0 for unknown" and k["entry"] == 0 and k["cost"])]
    whole = pattern in ("total", "all and total", "some and total", "first of three and total", "0 for unknown")
    tells = pattern != "0 for unknown" and (not any(L.able(k) for k in unknown) or whole and len(unknown) == 1)
    size = n + (adults := R.choice([1, 1, 1, 2, 2]))
    top = L.MEDIAN[year] * (0.52 + 0.16 * (size - 1)) * 0.55
    pay = 100 * R.randrange(80, int(top // 100))
    h = home(kind, kids, "sum" if whole else None, pay, tuple(R.randrange(22, 46) for _ in range(adults)), year, county, note=pattern, tells=tells)
    h["hours"] = hours
    return h


def second_parent():
    """Couples in which one parent is at home in some months. What is entered about that parent differs; the charges as in the other homes."""
    year, county = R.choice([2025, 2026]), R.choice(L.REGIONS)
    kids = [draw_kid(False, county, year) for _ in range(R.choices([1, 2], [60, 40])[0])]
    how = R.choices(["all care, all year", "some hours, all year", "all care, one month", "some hours, one month", "some months", "from a month on", "certified hours kept", "able, not entered", "not able, not entered"], [15, 15, 10, 10, 10, 10, 10, 10, 10])[0]
    month, usual = R.randrange(1, 12), R.choice([5, 10, 15, 20, 25])
    some = {m: R.choice([10, 20, 40]) for m in sorted(R.sample(range(1, 13), 3))}
    for k in kids:
        h = k["hours"]
        cover, keep, second = [0] * 12, None, {}
        if how == "all care, all year":
            cover, second = [h] * 12, {FULL: True}
        elif how == "some hours, all year":
            cover, second = [min(usual, h)] * 12, {COVERED: min(usual, h)}
        elif how == "all care, one month":
            cover[month - 1] = h
            second = R.choice([{FULL: {month: True}}, {COVERED: {month: h}}])
        elif how == "some hours, one month":
            cover[month - 1] = min(usual, h)
            second = {COVERED: {month: min(usual, h)}}
        elif how == "some months":
            for m, c in some.items():
                cover[m - 1] = min(c, h)
            second = {COVERED: {m: min(c, h) for m, c in some.items()}}
        elif how == "from a month on":
            cover[month:] = [h] * (12 - month)
            second = {FULL: {m: True for m in range(month + 1, 13)}}
        elif how == "certified hours kept":
            cover, keep = [h] * 12, [m <= month for m in range(1, 13)]
            second = {FULL: True, KEEP: {m: True for m in range(1, month + 1)}}
        elif how == "able, not entered":
            cover = [h] * 12
        k.update(cover=cover, keep=keep, second=second)
    pattern = R.choices(["total", "all and total", "all"], [60, 20, 20])[0]
    for k in kids:
        if pattern == "total":
            k["entry"] = None
    top = L.MEDIAN[year] * (0.52 + 0.16 * (len(kids) + 1)) * 0.55
    tells = "not entered" not in how and (pattern != "total" or len(kids) == 1 or how == "all care, all year")
    return home("second parent", kids, None if pattern == "all" else "sum", 100 * R.randrange(80, int(top // 100)), (R.randrange(22, 46), R.randrange(22, 46)), year, county, note=f"{pattern}; {how}", tells=tells, earners=1)


def older_child(by_hours):
    """Only a family total, and an older child in care with hours entered. The older child's price: $5 to $12 an hour, or $50 to $1,000 a month whatever the hours."""
    year, county = R.choice([2025, 2026]), R.choice(L.REGIONS)
    kids = [draw_kid(False, county, year) for _ in range(R.choice([1, 1, 2]))] + [draw_kid(True, county, year)]
    if not by_hours:
        kids[-1].update(cost=5 * R.randrange(10, 201))
    for k in kids:
        k["entry"] = None
    pay = 100 * R.randrange(80, int(L.MEDIAN[year] * (0.52 + 0.16 * len(kids)) * 0.55 // 100))
    return home("older child in care, " + ("price by the hour" if by_hours else "price apart from the hours"), kids, "sum", pay, (R.randrange(22, 46),), year, county, note="total", tells=False)


def all_homes():
    R.seed(11445)
    homes = list(named())
    homes += [drawn("random") for _ in range(1000)]
    homes += [drawn("three, prices follow the rates", "first of three and total") for _ in range(200)]
    homes += [drawn("three, one price for all", "first of three and total", True) for _ in range(200)]
    homes += [second_parent() for _ in range(300)]
    homes += [older_child(by_hours) for by_hours in (True, False) for _ in range(200)]
    for n, h in enumerate(homes):
        h["id"] = n
    return homes


def neighbours(year):
    second = {COVERED: 20, FULL: False, KEEP: False}  # entries for the whole year
    first = home("neighbour with charges and hours", [kid(3, 40, 1500, cover=[20] * 12, second=second), kid(9, 20, 100)], "sum", 30_000, (33, 35), year)
    other = home("neighbour with a total alone", [kid(2, 45, 900, entry=None, cover=[20] * 12, second=second), kid(15, 12, 250, entry=None)], "sum", 20_000, (41,), year, L.REGIONS[2])
    third = home("neighbour with a 0 and an older child's charge", [kid(5, 40, 0, cover=[20] * 12, second=second), kid(16, 10, 300, hours_entered=False)], None, 15_000, (28,), year)
    return [first, other, third]
