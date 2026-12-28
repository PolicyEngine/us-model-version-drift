"""Made-up Virginia homes: what is true, what is entered, and the lawful grant. Nothing here reads the model."""
import itertools
import random

import va_law

R = random.Random(20261228_11545)
PAY, HOURS, SS, CARE = "employment_income_before_lsr", "weekly_hours_worked_before_lsr", "social_security_retirement", "pre_subsidy_care_expenses"
PAYER, BILL, MONTH_HOURS = "va_tanf_dependent_care_payer_id", "va_tanf_dependent_care_expenses", "va_tanf_dependent_care_monthly_hours"
COUNT, INCAPABLE, STUDENT = "own_children_in_household", "is_incapable_of_self_care", "is_full_time_college_student"
COUNTY = {3: "ARLINGTON_COUNTY_VA", 2: "HENRICO_COUNTY_VA"}


def P(name, age, wage=0, hours=0, *, unit=True, other=0, month_hours=None, child=False, incapable=False, student=False, children=0, parents=(), ret=0, pair=None):
    return dict(name=name, age=age, wage=wage, hours=hours, unit=unit, other=other, month_hours=month_hours, child=child, incapable=incapable, student=student, children=children, parents=parents, ret=ret, pair=pair)


def home(kind, note, year, people, bills, group=3, hours=True, counts=False, ids=False, payers=(), split=(), extra=None, law=None, total=None, ordinary=False, why=""):
    """bills: {name: (dollars a month, payer or None)}. payers and split: the persons in care whose payer or own bill is entered."""
    number = {p["name"]: 101 + i for i, p in enumerate(people)}
    place = {p["name"]: i for i, p in enumerate(people)}
    y, entered = str(year), {}
    for p in people:
        e = {"age": p["age"], "person_id": number[p["name"]]}
        if p["wage"]:
            e[PAY] = round(p["wage"] * 12, 2)
        if p["hours"] and (hours is True or (hours and p["name"] in hours)):
            e[HOURS] = p["hours"]
        if p["month_hours"] is not None:
            e[MONTH_HOURS] = {y: p["month_hours"] * 12}
        if p["other"]:
            e[SS] = p["other"] * 12
        if p["incapable"]:
            e[INCAPABLE] = True
            if p["name"] in bills:
                e[CARE] = bills[p["name"]][0] * 12
        if p["student"]:
            e[STUDENT] = True
        if counts and p["children"] and (counts is True or p["name"] in counts):
            e[COUNT] = p["children"]
        if ids and p["parents"] and p["child"]:
            for i, parent in enumerate(p["parents"][:2]):
                e[f"parent_{i + 1}_id"] = number[parent]
        if p["name"] in payers and bills.get(p["name"], (0, None))[1]:
            e[PAYER] = {y: number[bills[p["name"]][1]]}
        if p["name"] in split:
            e[BILL] = {y: round(bills.get(p["name"], (0, None))[0] * 12, 2)}
        e.update((extra or {}).get(p["name"], {}))
        entered[p["name"]] = e
    care = sum(b for n, (b, _) in bills.items() if not people[place[n]]["incapable"])
    index = [(people[place[n]]["age"], b, place[payer] if payer else None) for n, (b, payer) in bills.items() if people[place[n]]["unit"] and (people[place[n]]["child"] or people[place[n]]["incapable"])]
    answer = va_law.year_grant(year, group, people, index)
    workers = [i for i, p in enumerate(people) if p["unit"] and p["wage"] > 0]
    others = set()
    for choice in itertools.product(workers or [None], repeat=len(index)):  # every payer that the entries allow
        if all(c == i[2] for c, i, n in zip(choice, index, [n for n in bills if people[place[n]]["unit"]]) if n in payers):
            others.add(va_law.year_grant(year, group, people, [(a, b, c) for (a, b, _), c in zip(index, choice)]))
    return dict(kind=kind, note=note, year=year, group=group, people=entered, returns=[p["ret"] for p in people], pairs=[p["pair"] for p in people], care=round((care if total is None else total) * 12, 2),
                law=answer if law is None else law, by_rule=answer, lawful=sorted(others | {answer}), ordinary=ordinary, why=why, bills={n: b for n, b in bills.items()}, relative=any(not p["unit"] for p in people))


def full_or_part(full=None):
    """Pay and hours that go together: full time from 30 hours."""
    full = R.random() < 0.55 if full is None else full
    return (R.randrange(40, 131) * 10, R.choice((30, 32, 35, 38, 40, 40, 40))) if full else (R.randrange(15, 111) * 10, R.choice((8, 10, 12, 15, 18, 20, 20, 24, 25, 28, 29)))


def kids(number, parents=("parent",), ret=0):
    ages = sorted((R.choice((0, 1, 1, 2, 3, 4, 5, 6, 8, 10, 12)) for _ in range(number)))
    return [P(f"child{i + 1}", a, child=True, parents=parents, ret=ret) for i, a in enumerate(ages)]


def care_for(children, payer, share=0.8):
    bills = {c["name"]: (R.choice((40, 60, 80, 100, 120, 125, 150, 175, 175, 200, 200, 250, 300, 350, 400)) if i == 0 or R.random() < share else 0, payer) for i, c in enumerate(children)}
    return bills


def place():
    return R.choices((3, 2), (6, 4))[0]


def links():
    """Most homes enter neither the child count nor the parents' numbers."""
    x = R.random()
    return dict(counts=x < 0.3, ids=0.3 <= x < 0.4)


def ordinary(number, year):
    what = R.choices(("one parent, no care bill", "one parent, 30 hours or more, care bill", "one parent, part time, care bill", "one parent, hours left out, care bill", "couple, one earner, care bill", "couple, two earners, care bill", "grandparent at home, care bill"), (35, 20, 15, 10, 8, 7, 5))[0]
    children = R.choices((1, 2, 3), (50, 35, 15))[0]
    more = dict(group=place(), ordinary=True, **links())
    if what.startswith("one parent"):
        full = {"one parent, 30 hours or more, care bill": True, "one parent, part time, care bill": False}.get(what, R.random() < 0.75 if "left out" in what else None)
        w, h = full_or_part(full)
        some = kids(children)
        bills = {} if "no care" in what else care_for(some, "parent")
        return home(what, f"{children} children", year, [P("parent", R.randrange(20, 46), w, h, children=children), *some], bills, hours="left out" not in what, **more)
    if what.startswith("couple"):
        married = R.random() < 0.75
        some = kids(children, ("parent", "spouse"))
        two = "two" in what
        (w1, h1), (w2, h2) = full_or_part(), full_or_part() if two else (0, 0)
        if two:
            w1, w2 = round(w1 * 0.6, -1), round(w2 * 0.5, -1)
        payer = R.choice(("parent", "spouse")) if two else "parent"
        people = [P("parent", R.randrange(20, 46), w1, h1, children=children, pair=1), P("spouse", R.randrange(20, 46), w2, h2, children=children, pair=1), *some]
        note = "one earner" if not two else {2: "both full time", 1: "different hours", 0: "both part time"}[(h1 >= 30) + (h2 >= 30)]
        return home(what, note, year, people, care_for(some, payer), **more)
    w, h = full_or_part()
    some = kids(children)
    x = R.random()
    pay, week = (0, 0)
    income = 0 if x < 0.4 else R.randrange(20, 151) * 10
    if x >= 0.8:
        (pay, week), income = full_or_part(), 0
    note = "no income" if x < 0.4 else "wages" if x >= 0.8 else "Social Security"
    people = [P("parent", R.randrange(20, 40), w, h, children=children), P("grandparent", R.randrange(62, 78), pay, week, unit=False, other=income, children=1, ret=1), *some]
    return home(what, note, year, people, care_for(some, "parent"), **more)


def rare(number, year):
    what = R.choice(("two workers, bills entered for each child", "two workers, payer entered", "two workers and a student of 20", "one parent, bills entered for each child", "one parent, monthly hours entered", "incapacitated spouse", "child alone on another return",
                     "unmarried parents on two returns", "working grandparent, parent at home", "grandparent and parent both work, bills entered for each child", "grown daughter on the same return", "grown daughter on her own return", "bills entered for one of two children", "three adults, one of them incapacitated"))
    more = dict(group=place(), **links())
    n = R.choices((1, 2, 3), (35, 45, 20))[0]
    w, h = full_or_part()
    names = [f"child{i + 1}" for i in range(n)]
    if what.startswith("two workers") or what.startswith("three adults"):
        some = kids(n, ("parent", "spouse"))
        (w1, h1), (w2, h2) = R.sample((full_or_part(True), full_or_part(False)), 2)
        payer = R.choice(("parent", "spouse"))
        people = [P("parent", 34, round(w1 * 0.6, -1), h1, children=n, pair=1), P("spouse", 33, round(w2 * 0.5, -1), h2, children=n, pair=1), *some]
        bills = care_for(some, payer, 0.5)
        if "student" in what:
            people.append(P("student", 20, student=True, unit=False, parents=("parent", "spouse")))
        if "three" in what:  # by law the uncle is outside the unit
            people.append(P("uncle", 40, incapable=True, unit=False, ret=1))
        return home(what, "different hours", year, people, bills, split=names if "each child" in what or R.random() < 0.3 else (), payers=names if "payer" in what else (), **more)
    some = kids(n)
    parent = P("parent", 31, w, h, children=n)
    if what == "one parent, bills entered for each child":
        return home(what, "full time" if h >= 30 else "part time", year, [parent, *some], care_for(some, "parent", 0.5), split=names, **more)
    if what == "one parent, monthly hours entered":
        parent["month_hours"] = R.choice((40, 80, 119, 120, 121, 160))
        return home(what, "120 hours or more" if parent["month_hours"] >= 120 else "below 120 hours", year, [parent, *some], care_for(some, "parent"), **more)
    if what == "incapacitated spouse":
        for c in some:
            c["parents"] = ("parent", "spouse")
        bills = care_for(some, "parent")
        if R.random() < 0.5:
            bills["spouse"] = (R.choice((100, 175, 300)), "parent")
        parent["pair"] = 1
        return home(what, ("with" if "spouse" in bills else "without") + " a bill of their own", year, [parent, P("spouse", 35, incapable=True, children=n, pair=1), *some], bills, **more)
    if what == "child alone on another return":
        some = kids(1, ret=1)
        parent["children"] = 1
        return home(what, "full time" if h >= 30 else "part time", year, [parent, *some], care_for(some, "parent"), hours=R.random() < 0.7, split=("child1",) if R.random() < 0.3 else (), **more)
    if what == "unmarried parents on two returns":
        some = kids(n, ("parent", "partner"))
        w2, h2 = full_or_part()
        parent.update(wage=round(w * 0.6, -1))
        note = "nothing entered about the parents" if not more["counts"] and not more["ids"] else "both counts entered" if more["counts"] else "parents' numbers entered"
        return home(what, note, year, [parent, P("partner", 32, round(w2 * 0.5, -1), h2, children=n, ret=1), *some], care_for(some, R.choice(("parent", "partner"))), split=names if R.random() < 0.3 else (), **more)
    if what == "bills entered for one of two children":
        some = kids(2)
        parent["children"] = 2
        return home(what, "full time" if h >= 30 else "part time", year, [parent, *some], care_for(some, "parent"), split=("child1",), **more)
    w2, h2 = full_or_part()
    if what == "working grandparent, parent at home":
        parent.update(wage=0, hours=0)
        return home(what, "full time" if h2 >= 30 else "part time", year, [parent, P("grandparent", 60, w2, h2, unit=False, children=1, ret=1), *some], {k: (b, None) for k, (b, _) in care_for(some, None).items()}, **more)
    if what.startswith("grandparent and parent"):
        return home(what, "different hours" if (h >= 30) != (h2 >= 30) else "the same", year, [parent, P("grandparent", 60, round(w2 * 0.5, -1), h2, unit=False, children=1, ret=1), *some], care_for(some, "parent", 0.5), split=names, **more)
    same = "same" in what
    parent.update(age=41, children=n + 1)
    if R.random() < 0.5:
        parent.update(wage=0, hours=0)
    daughter = P("daughter", R.randrange(19, 24), round(w2 * 0.6, -1), h2, unit=False, ret=0 if same else 1, parents=("parent",))
    works = parent["wage"] > 0
    return home(what, ("mother works" if works else "mother doesn't work") + (", her count entered" if more["counts"] else ""), year, [parent, daughter, *some], {k: (b, "parent" if works else None) for k, (b, _) in care_for(some, None).items()}, **more)


def named():
    out = []

    def n(note, people, bills, law, year=2026, **more):
        out.append(home("named", note, year, people, bills, law=law, **more))

    def one(wage, hours, **k):
        return P("parent", 30, wage, hours, children=k.pop("children", 1), **k)

    kid, old, baby = P("child", 5, child=True, parents=("parent",)), P("older", 8, child=True, parents=("parent",)), P("child", 1, child=True, parents=("parent",))
    c175 = {"child": (175, "parent")}
    two = {"child": (175, "parent"), "older": (175, "parent")}
    # table of the description
    n("T1 40 hours, child of 5, $175", [one(800, 40), kid], c175, 2310)
    n("T2 12 hours, child of 5, $175", [one(800, 12), kid], c175, 1650)
    n("T3 12 hours, child of 1, $200", [one(800, 12), baby], {"child": (200, "parent")}, 1650)
    n("T3 at 40 hours", [one(800, 40), baby], {"child": (200, "parent")}, 2610)
    n("T4 12 hours, children of 5 and 8, $175 each", [one(800, 12, children=2), kid, old], two, 4266)
    n("T4 at 40 hours", [one(800, 40, children=2), kid, old], two, 5586)
    pair = lambda w1, h1, w2, h2, **k: [P("parent", 30, w1, h1, children=1, pair=1), P("spouse", 32, w2, h2, children=1, pair=1, **k)]
    n("T5 couple with 12 hours and $450 each", [*pair(450, 12, 450, 12), kid], c175, 1866)
    n("T6 couple, one works 12 hours for $900", [*pair(900, 12, 0, 0), kid], c175, 1866)
    n("T7 couple 40 hours $700 and 12 hours $200, the first pays, payer not entered", [*pair(700, 40, 200, 12), kid], c175, 2526)
    n("T7 the same, the second pays, payer not entered", [*pair(700, 40, 200, 12), kid], {"child": (175, "spouse")}, 1866)
    n("T8 the same, the second pays, payer entered", [*pair(700, 40, 200, 12), kid], {"child": (175, "spouse")}, 1866, payers=("child",))
    n("T8 the first pays, payer entered", [*pair(700, 40, 200, 12), kid], c175, 2526, payers=("child",))
    n("T9 40 hours, incapacitated spouse without a bill, $360 for the child", [*pair(800, 40, 0, 0, incapable=True), kid], {"child": (360, "parent")}, 3486)
    n("T9b 12 hours, incapacitated spouse and child, $175 each", [*pair(800, 12, 0, 0, incapable=True), kid], {"child": (175, "parent"), "spouse": (175, "parent")}, 4266)
    n("T10 40 hours, the only child alone on another return", [one(800, 40), {**kid, "ret": 1}], c175, 2310)
    n("T10 with 12 hours", [one(800, 12), {**kid, "ret": 1}], c175, 1650)
    n("T10 with 40 hours, hours left out", [one(800, 40), {**kid, "ret": 1}], c175, 2310, hours=False)
    gran = lambda **k: P("grandmother", k.pop("age", 66), k.pop("wage", 0), k.pop("hours", 0), unit=False, children=1, ret=1, **k)
    n("T11 12 hours, grandmother without income", [one(800, 12), gran(), kid], c175, 1650)
    # the second repair
    more_kid = {"child": (350, "parent"), "older": (0, "parent")}
    n("B1 couple 40 and 12 hours, $350 for one of two children, bills entered, the first pays", [*pair(700, 40, 200, 12), kid, old], more_kid, 3783, split=("child", "older"))
    n("B1 the same, the second pays", [*pair(700, 40, 200, 12), kid, old], {"child": (350, "spouse"), "older": (0, "spouse")}, 3123, split=("child", "older"))
    n("B2 the same with only the total of $350 entered", [*pair(700, 40, 200, 12), kid, old], more_kid, 3783)
    n("B2 the total of $350 is $175 for each child", [*pair(700, 40, 200, 12), kid, old], two, 5883)
    n("B3 $175 each, the second pays for the first child (entered), the first for the other (not entered)", [*pair(700, 40, 200, 12), kid, old], {"child": (175, "spouse"), "older": (175, "parent")}, 5223, split=("child", "older"), payers=("child",))
    n("B4 $350 for the only child, incapacitated uncle without a bill", [*pair(700, 40, 200, 12), P("uncle", 40, incapable=True, unit=False, ret=1), kid], {"child": (350, "parent")}, 2526)
    n("B5 $350 for the child of 5, a student of 20 on the return", [*pair(700, 40, 200, 12), kid, P("student", 20, student=True, unit=False)], {"child": (350, "parent")}, 2526)
    n("B6 bills entered, the total left out", [*pair(700, 40, 200, 12), kid], c175, 2526, split=("child",), total=0)
    # further from the law
    n("F1 12 hours, grandmother with $200 of Social Security", [one(800, 12), gran(other=200), kid], c175, 1650)
    for income in (100, 120, 126, 130, 200, 270, 279, 285, 300, 500):
        n(f"F1 grandmother with ${income}", [one(800, 12), gran(other=income), kid], c175, 1650)
    grown = lambda wage, hours, ret=0: P("daughter", 19, wage, hours, unit=False, ret=ret, parents=("parent",))
    n("F2 mother without work, grown daughter 12 hours $800 on the same return", [one(0, 0, children=2), grown(800, 12), kid], {"child": (175, None)}, 5868)
    n("F2 the same with the mother's count entered", [one(0, 0, children=2), grown(800, 12), kid], {"child": (175, None)}, 5868, counts=True)
    n("F3 mother and grown daughter 12 hours $400 each on the same return", [one(400, 12, children=2), grown(400, 12), kid], c175, 5490)
    n("F4 mother without work, daughter 12 hours $800 on her own return", [one(0, 0, children=2), grown(800, 12, 1), kid], {"child": (175, None)}, 5868)
    n("F5 mother without work, grandmother of 55 with 12 hours and $800, two children, $350 for one, bills entered", [one(0, 0, children=2), gran(age=55, wage=800, hours=12), kid, old], {"child": (350, None), "older": (0, None)}, 7044, split=("child", "older"))
    n("F6 12 hours $400, grandmother of 55 with 40 hours and $500, two children, $350 for one, bills entered", [one(400, 12, children=2), gran(age=55, wage=500, hours=40), kid, old], more_kid, None, split=("child", "older"))
    n("G1 mother and grandmother of 55 both 12 hours $400, no count", [one(400, 12), gran(age=55, wage=400, hours=12), kid], c175, None)
    n("G2 the same, both counts entered", [one(400, 12), gran(age=55, wage=400, hours=12), kid], c175, None, counts=True)
    n("G3 mother without work, grandmother of 55 12 hours $800, both counts entered", [one(0, 0), gran(age=55, wage=800, hours=12), kid], {"child": (175, None)}, 5868, counts=True)
    partner = P("partner", 32, 450, 12, children=1, ret=1)
    child2 = {**kid, "parents": ("parent", "partner")}
    n("U1 unmarried parents on two returns, 12 hours and $450 each, nothing entered", [one(450, 12), partner, child2], c175, 1866)
    n("U2 the same, both counts entered", [one(450, 12), partner, child2], c175, 1866, counts=True)
    n("U3 the same, the parents' numbers entered", [one(450, 12), partner, child2], c175, 1866, ids=True)
    n("U4 the same, payer entered", [one(450, 12), partner, child2], c175, 1866, payers=("child",))
    minor = {"parent": {"is_mother": True, "va_tanf_minor_parent_exempt": {"2026": True}}}
    n("Y1 parent of 17 alone with a child of 1, 12 hours, $200", [P("parent", 17, 800, 12, children=1), baby], {"child": (200, "parent")}, 1650, extra=minor)
    # limits and a step beside them
    for hours, law in ((29.99, 1650), (30, 2310), (30.01, 2310)):
        n(f"L1 {hours} hours a week", [one(800, hours), kid], c175, law)
    for hours, law in ((119.99, 1650), (120, 2310), (120.01, 2310)):
        n(f"L2 {hours} hours in the month", [one(800, 20, month_hours=hours), kid], c175, law)
    for care in (119.99, 120, 120.01, 174.99, 175, 175.01):
        n(f"L3 40 hours, care of ${care}", [one(800, 40), kid], {"child": (care, "parent")}, None)
        n(f"L3 12 hours, care of ${care}", [one(800, 12), kid], {"child": (care, "parent")}, None)
    for care in (199.99, 200, 200.01):
        n(f"L4 40 hours, child of 1, care of ${care}", [one(800, 40), baby], {"child": (care, "parent")}, None)
        n(f"L4 40 hours, child of 2, care of ${care}", [one(800, 40), {**baby, "age": 2}], {"child": (care, "parent")}, None)
    for pay, law in ((957.74, 138), (957.75, 138), (957.76, 48), (965.74, 30), (965.75, 30), (965.76, 0)):
        n(f"L5 12 hours, pay of ${pay}", [one(pay, 12), kid], c175, law)
    for pay, law in ((973.99, 642), (974.00, 642), (974.01, 0)):
        n(f"L6 40 hours, pay of ${pay}", [one(pay, 40), kid], c175, law)
    for care in (174.99, 175, 175.01):
        n(f"L7 couple 40 and 12 hours, one of two children with a bill of ${care}, bills entered", [*pair(700, 40, 200, 12), kid, old], {"child": (care, "parent"), "older": (0, "parent")}, None, split=("child", "older"))
    for hours in (29.99, 30):
        n(f"L8 couple 40 and {hours} hours, $350 for one of two children, bills entered", [*pair(700, 40, 200, hours), kid, old], more_kid, 3783, split=("child", "older"))
    n("Z1 T1 in 2025", [one(800, 40), kid], c175, None, year=2025)
    n("Z2 T2 in 2025", [one(800, 12), kid], c175, None, year=2025)
    return out


def all_homes():
    R.seed(20261228_11545)
    homes = [ordinary(n, 2025 + n % 2) for n in range(1300)] + [rare(n, 2025 + n % 2) for n in range(560)] + named()
    for n, h in enumerate(homes):
        h["id"] = n
    return homes


def neighbours(year):
    """Homes that stand before another one. Each enters is_parent, which the model works out itself, and every entry that the deduction reads."""
    y = str(year)
    kid = P("child", 5, child=True, parents=("parent",))
    one = home("n", "a part-time parent", year, [P("parent", 30, 800, 12, children=1), kid], {"child": (175, "parent")}, payers=("child",), split=("child",), extra={"parent": {"is_parent": True}})
    two = home("n", "a couple with different hours", year, [P("parent", 30, 700, 40, children=1, pair=1), P("spouse", 32, 200, 12, children=1, pair=1), kid], {"child": (350, "spouse")}, counts=True, extra={"spouse": {"is_parent": True, MONTH_HOURS: {y: 600}}})
    three = home("n", "a grown daughter on the return", year, [P("parent", 45, 0, 0, children=2), P("daughter", 20, 900, 20, unit=False), {**kid, "ret": 1}], {"child": (100, None)}, ids=True, extra={"parent": {"is_parent": True}, "daughter": {"is_parent": False}})
    return [one, two, three]


if __name__ == "__main__":
    import collections

    homes = all_homes()
    print(len(homes), collections.Counter(h["kind"] for h in homes).most_common())
    print("paid by law", sum(h["law"] > 0 for h in homes), "the entries can't tell", sum(len(h["lawful"]) > 1 for h in homes))
    bad = [(h["note"], h["law"], h["by_rule"]) for h in homes if h["law"] != h["by_rule"]]
    print("named homes where my rule and the amount worked out by hand differ:", bad)
    for h in homes:
        if h["note"][:2] in ("F6", "G1", "G2", "Z1", "Z2", "L3", "L4", "L7"):
            print(h["note"], h["law"])
