"""Made-up Maine homes for cash aid (TANF), with facts, entries and the lawful amount of each. Nothing here reads the model.

Facts and entries are kept apart: a home can get workers' compensation for four months and enter only the year's total.
"""

import random

import mn_law

R = random.Random(11580202612)
MONTHS = range(1, 13)
WAGE, COMP, GIFT = "employment_income_before_lsr", "workers_compensation", "financial_assistance"
LUMP, HELD, MONTHLY = "me_tanf_workers_compensation_lump_sum", "me_tanf_workers_compensation_withholding", "me_tanf_cash_gifts"
SCHOOL, FULL, K12, PART, HOURS = "is_in_secondary_school", "is_full_time_student", "is_in_k12_school", "is_part_time_college_student", "weekly_hours_worked_before_lsr"


def home(kind, note, year, people, unit, wages=(), social_security=0, compensation=None, gifts=None, bank=0, lump=None, returns=None, couples=(), units=None, unsure=False):
    """people: {name: entries}; unit: how many people the case has by law; the rest are the facts that mn_law.year takes."""
    facts = dict(year=year, people=unit, wages=list(wages), social_security=social_security, compensation=compensation or [0] * 12, gifts=gifts or [0] * 14, bank=bank, lump=lump or {})
    h = dict(kind=kind, note=note, year=year, people=people, returns=returns or [list(people)], couples=[list(c) for c in couples], units=units or [list(people)], unsure=unsure)
    h["law"], h["law_kept"], h["law_none"] = (mn_law.year(facts, r) for r in ("all", "kept", "none"))
    return h


def put(person, **entries):
    person.update({k: v for k, v in entries.items() if v is not None})


def teen(year):
    """A parent of 17 or 18 with a baby: alone, with an older partner, or at her own mother's."""
    way = R.choices(("17 alone", "18 alone", "at her mother's", "older partner"), (45, 20, 25, 10))[0]
    age = 18 if way == "18 alone" else 17
    wage = R.randrange(200, 901, 50) if R.random() < 0.7 else 0
    pupil = R.random() < 0.8
    mother, baby = {"age": age}, {"age": R.choice((0, 1))}
    put(mother, **{WAGE: wage * 12 or None})
    style = R.choices(("school", "both", "nothing"), (40, 30, 30))[0] if pupil else "nothing"
    if style != "nothing":
        put(mother, **{SCHOOL: True, FULL: True if style == "both" or age == 18 else None})
    bank = 0
    if way == "at her mother's":
        grandmother_wage = R.choice((0, 0, 300, 600, 900, 1200))
        people = {"adult0": {"age": R.randrange(34, 50)}, "teen": mother, "baby": baby}
        put(people["adult0"], **{WAGE: grandmother_wage * 12 or None})
        own = R.random() < 0.2
        if own:
            mother["is_tax_unit_head"] = people["adult0"]["is_tax_unit_head"] = True
        wages = [grandmother_wage] + ([] if pupil else [wage])
        return home("random", "parent of 17 at her mother's", year, people, 3, wages, returns=[["adult0"], ["teen", "baby"]] if own else None, unsure=pupil and style == "nothing" and wage > 0)
    if way == "older partner":
        people = {"adult0": {"age": R.randrange(19, 23)}, "teen": mother, "baby": baby}
        partner_wage = R.choice((0, 400, 800, 1200))
        put(people["adult0"], **{WAGE: partner_wage * 12 or None})
        entered = R.random() < 0.5
        if entered:
            people["adult0"]["is_tax_unit_head"] = mother["is_tax_unit_spouse"] = True
        return home("random", "parent of 17 with an older partner, " + ("spouse entered" if entered else "no role entered"), year, people, 3, [partner_wage, wage], couples=[("adult0", "teen")], unsure=not entered and wage > 0 and style != "nothing")
    entered = age == 17 and R.random() < 0.5
    if entered:
        mother["is_tax_unit_head"] = True
    counted = R.random() < 0.3
    if counted:
        mother["own_children_in_household"] = 1
    say = "18" if age == 18 else "17, head entered" if entered else "17, child count entered" if counted else "17, no role entered"
    return home("random", f"parent of {say}, alone with a baby", year, {"teen": mother, "baby": baby}, 2, [wage], unsure=age == 17 and not entered and not counted)


def random_home(year):
    if R.random() < 0.03:
        return teen(year)
    shape = R.choices(("one parent", "couple", "third adult"), (60, 25, 15))[0]
    what = R.choices(("none", "compensation", "gifts", "pupil"), (40, 20, 20, 20))[0]
    people, note, unsure, extra = {}, "no entry of this change", False, {}
    people["adult0"] = {"age": R.randrange(24, 51)}
    if shape == "couple":
        people["adult1"] = {"age": R.randrange(24, 51)}
    unit = 2 if shape == "couple" else 1
    youngest_parent = min(p["age"] for p in people.values())
    top = min(youngest_parent - 16, 17)
    kids = R.choice((1, 1, 2))
    wages, social_security = [], 0
    draw = R.random()
    if draw < 0.35:
        social_security = R.randrange(200, 501, 25)
        people["adult0"]["social_security"] = social_security * 12
    elif draw < 0.65:
        wages.append(R.randrange(200, 1501, 50))
        people["adult0"][WAGE] = wages[0] * 12
    bank = 0 if R.random() < 0.7 else R.randrange(100, 12001, 100)
    if bank:
        people["adult0"]["bank_account_assets"] = bank
    ages = [R.randrange(0, top + 1) for _ in range(kids)]
    if what == "pupil":
        people["adult0"]["age"] = max(people["adult0"]["age"], 34)
        if "adult1" in people:
            people["adult1"]["age"] = max(people["adult1"]["age"], 34)
        ages[0] = R.randrange(14, 19)
    for i, age in enumerate(ages):
        people[f"kid{i}"] = {"age": age}
    unit += kids
    returns, couples = [list(people)], [("adult0", "adult1")] if shape == "couple" else []
    if shape == "third adult":
        who = R.choice(("grandparent", "partner", "grown sibling"))
        base = people["adult0"]["age"]
        people["other"] = {"age": base + 22 if who == "grandparent" else max(base - 2, 21) if who == "partner" else max(base - 18, 19)}
        returns.append(["other"])
    compensation, gifts, lump = [0] * 12, [0] * 14, {}
    if what == "compensation":
        receiver = "other" if shape == "third adult" and R.random() < 0.5 else "adult1" if shape == "couple" and R.random() < 0.5 else "adult0"
        month = R.randrange(1300, 3901, 50) if R.random() < 0.5 else R.randrange(100, 701, 25)
        if R.random() < 0.15:
            paid, when = R.randrange(1000, 20001, 500), R.randrange(1, 13)
            entered = R.random() < 0.5
            people[receiver][COMP] = paid
            if entered:
                people[receiver][LUMP] = {f"{year}-{when:02d}": paid}
            if receiver != "other":
                lump = {when: paid}
            note, unsure = "one-time compensation, " + ("its month entered" if entered else "entered for the year only"), not entered
        else:
            some = month >= 1300 and R.random() < 0.5
            start, count = (R.randrange(1, 13), R.randrange(1, 12)) if some else (1, 12)
            on = [((m - start) % 12) < count for m in MONTHS]
            people[receiver][COMP] = month * count
            held = 0
            note = "compensation for part of the year" if some else "compensation all year"
            unsure = some
            if not some and R.random() < 0.05:
                held = round(month / 4, 2)
                note += ", some withheld and entered"
                people[receiver][HELD] = {f"{year}-{m:02d}": held for m in MONTHS}
            if receiver != "other":
                compensation = [(month - held) * x for x in on]
        if receiver == "other":
            note, unsure = "compensation of an adult outside the case", True
    elif what == "gifts":
        gift = R.randrange(10, 51, 5) if R.random() < 0.5 else R.randrange(50, 301, 10)
        if R.random() < 0.15:
            for m in R.sample(MONTHS, R.choice((1, 2, 3))):
                gifts[m + 1] = R.randrange(50, 401, 25)
            people["adult0"][MONTHLY] = {f"{year}-{m:02d}": gifts[m + 1] for m in MONTHS if gifts[m + 1]}
            note = "gifts entered by month"
        else:
            before = R.random() < 0.5
            say = before and R.random() < 0.2
            gifts = [gift * before] * 2 + [gift] * 12
            people["adult0"][GIFT] = {str(year - 1): gift * 12, str(year): gift * 12} if say else gift * 12
            note = "gifts all year, " + ("also the year before, entered" if say else "also the year before, not entered" if before else "new in January")
            unsure = before and not say
    elif what == "pupil":
        kid = people["kid0"]
        wage = R.randrange(100, 901, 50)
        kid[WAGE] = wage * 12
        pupil = kid["age"] == 18 or R.random() < 0.93
        full = kid["age"] == 18 or R.random() < 0.9
        hours = None if R.random() < 0.7 else R.randrange(5, 46)
        put(kid, **{HOURS: hours})
        style = R.choices(("nothing", "school", "both", "k12"), (50, 30, 15, 5))[0] if pupil else "nothing"
        if style == "both" and full:
            put(kid, **{SCHOOL: True, FULL: True})
        elif style == "both":
            put(kid, **{SCHOOL: True, FULL: False})
        elif style == "school" or (style == "k12" and kid["age"] == 18):
            put(kid, **{SCHOOL: True})
        elif style == "k12":
            put(kid, **{K12: True})
        style = {"nothing": "no school entered", "school": "school entered", "both": "school and full time or part time entered", "k12": "K-12 entered"}[style]
        note = f"pupil of {kid['age'] if kid['age'] == 18 else '14 to 17'}, {style}" if pupil else "child of 14 to 17 who isn't at school"
        if not (pupil and (full or (hours or 15) < 35)):
            wages.append(wage)
    if note == "no entry of this change" and shape == "third adult":
        note += ", third adult"
    return home("random", note, year, people, unit, wages, social_security, compensation, gifts, bank, lump, returns, couples, unsure=unsure)


def named():
    out = []

    def add(note, people, unit, year=2026, **k):
        out.append(home("named", note, year, people, unit, **k))

    P = lambda **k: {"age": 30, **k}  # noqa: E731
    K = lambda age=8, **k: {"age": age, **k}  # noqa: E731
    flat = lambda x: [x] * 12  # noqa: E731
    gone = lambda x: [0, 0] + [x] * 12  # noqa: E731
    add("parent, child, none of the three", {"adult0": P(), "kid0": K()}, 2)
    add("parent, child, $1,000 of wages a month", {"adult0": P(**{WAGE: 12000}), "kid0": K()}, 2, wages=[1000])
    for x in (100, 100.01, 300, 786, 786.01):
        add(f"parent, child, compensation {x} a month", {"adult0": P(**{COMP: round(12 * x, 2)}), "kid0": K()}, 2, compensation=flat(x))
    add("parent, two children, compensation 600 a month", {"adult0": P(**{COMP: 7200}), "kid0": K(), "kid1": K(5)}, 3, compensation=flat(600))
    add("couple, one child, wages 800, compensation 500 a month", {"adult0": P(**{WAGE: 9600}), "adult1": P(**{COMP: 6000}), "kid0": K()}, 3, wages=[800], compensation=flat(500), couples=[("adult0", "adult1")])
    add("couple, two children, compensation 700 a month", {"adult0": P(), "adult1": P(**{COMP: 8400}), "kid0": K(), "kid1": K(5)}, 4, compensation=flat(700), couples=[("adult0", "adult1")])
    add("parent, child, compensation 500 a month, 200 withheld and entered", {"adult0": P(**{COMP: 6000, HELD: {f"2026-{m:02d}": 200 for m in MONTHS}}), "kid0": K()}, 2, compensation=flat(300))
    add("parent, child, compensation 2,000 a month for four months", {"adult0": P(**{COMP: 8000}), "kid0": K()}, 2, compensation=[2000] * 4 + [0] * 8, unsure=True)
    add("mother, child, grandmother with compensation 1,500 a month", {"adult0": P(), "kid0": K(5), "other": P(age=62, **{COMP: 18000})}, 2, returns=[["adult0", "kid0"], ["other"]], unsure=True)
    add("mother, child, grandmother with compensation 500 a month", {"adult0": P(), "kid0": K(5), "other": P(age=62, **{COMP: 6000})}, 2, returns=[["adult0", "kid0"], ["other"]], unsure=True)
    add("one payment of 6,000 in March, entered for the year only", {"adult0": P(**{COMP: 6000}), "kid0": K()}, 2, lump={3: 6000}, unsure=True)
    add("one payment of 6,000 in March, its month entered", {"adult0": P(**{COMP: 6000, LUMP: {"2026-03": 6000}}), "kid0": K()}, 2, lump={3: 6000})
    add("one payment of 12,000 in March, its month entered", {"adult0": P(**{COMP: 12000, LUMP: {"2026-03": 12000}}), "kid0": K()}, 2, lump={3: 12000})
    add("two payments of 2,000, March and July, months entered, and 300 a month", {"adult0": P(**{COMP: 7600, LUMP: {"2026-03": 2000, "2026-07": 2000}}), "kid0": K()}, 2, compensation=flat(300), lump={3: 2000, 7: 2000})
    for x in (3000, 3000.01):
        add(f"bank 7,000, one payment of {x} in March, its month entered", {"adult0": P(**{COMP: x, LUMP: {"2026-03": x}, "bank_account_assets": 7000}), "kid0": K()}, 2, bank=7000, lump={3: x})
    S = dict(social_security=300)
    for x in (50, 50.01, 100):
        add(f"social security 300, gifts {x} a month, new in January", {"adult0": P(**{GIFT: round(12 * x, 2), "social_security": 3600}), "kid0": K()}, 2, gifts=gone(x), **S)
    add("social security 300, gifts 100 a month, the year before too, not entered", {"adult0": P(**{GIFT: 1200, "social_security": 3600}), "kid0": K()}, 2, gifts=[100] * 14, unsure=True, **S)
    add("social security 300, gifts 100 a month, the year before too, entered", {"adult0": P(**{GIFT: {"2025": 1200, "2026": 1200}, "social_security": 3600}), "kid0": K()}, 2, gifts=[100] * 14, **S)
    for x in (150, 150.01, 200):
        add(f"social security 300, one gift of {x} in May, entered for May", {"adult0": P(**{MONTHLY: {"2026-05": x}, "social_security": 3600}), "kid0": K()}, 2, gifts=[0] * 6 + [x] + [0] * 7, **S)
    for age, entries, full in ((16, {SCHOOL: True}, True), (16, {SCHOOL: True, FULL: True}, True), (16, {K12: True}, True), (16, {}, True), (17, {SCHOOL: True}, True), (18, {SCHOOL: True, FULL: True}, True), (18, {SCHOOL: True}, True), (19, {SCHOOL: True, FULL: True}, False)):
        say = " and ".join(entries) or "no school entry"
        add(f"parent, pupil of {age}, wages 600 a month, {say}", {"adult0": P(age=45, **({} if age < 19 else {})), "kid0": K(age, **{WAGE: 7200}, **entries), "kid1": K()}, 3 if age < 19 else 2, wages=[] if full else [600], unsure=age == 19)
    for hours in (34.99, 35):
        add(f"parent, part-time pupil of 17, wages 600 a month, {hours} hours", {"adult0": P(age=45), "kid0": K(17, **{WAGE: 7200, SCHOOL: True, FULL: False, HOURS: hours})}, 2, wages=[] if hours < 35 else [600])
    add("parent, child of 17 who isn't at school, wages 600 a month", {"adult0": P(age=45), "kid0": K(17, **{WAGE: 7200, SCHOOL: False})}, 2, wages=[600])
    add("parent with wages of 800, pupil of 16 with 300 a month", {"adult0": P(age=45, **{WAGE: 9600}), "kid0": K(16, **{WAGE: 3600, SCHOOL: True})}, 2, wages=[800])
    T = lambda age, **k: {"age": age, WAGE: 7200, SCHOOL: True, **k}  # noqa: E731
    B = {"age": 0}
    for age in (16, 17):
        add(f"parent of {age} alone with a baby, wages 600 a month, school and head entered", {"teen": T(age, is_tax_unit_head=True), "baby": dict(B)}, 2, wages=[600])
    add("the same at 17 with full-time school entered too", {"teen": T(17, is_tax_unit_head=True, **{FULL: True}), "baby": dict(B)}, 2, wages=[600])
    add("the same at 17 with the child count in place of the role", {"teen": T(17, own_children_in_household=1), "baby": dict(B)}, 2, wages=[600])
    add("the same at 17 with neither", {"teen": T(17), "baby": dict(B)}, 2, wages=[600], unsure=True)
    for age in (18, 19):
        add(f"parent of {age} at school full time alone with a baby, wages 600 a month, no role entered", {"teen": T(age, **{FULL: True}), "baby": dict(B)}, 2, wages=[600])
    add("parent of 18 (head) and spouse of 17 with a baby, the spouse at school with wages of 600", {"adult0": {"age": 18, "is_tax_unit_head": True}, "teen": T(17, is_tax_unit_spouse=True), "baby": dict(B)}, 3, wages=[600], couples=[("adult0", "teen")])
    add("the same without roles", {"adult0": {"age": 18}, "teen": T(17), "baby": dict(B)}, 3, wages=[600], couples=[("adult0", "teen")], unsure=True)
    add("parent of 17 with a baby at her mother's, on a return of her own, wages 600, at school", {"adult0": P(age=38, is_tax_unit_head=True), "teen": T(17, is_tax_unit_head=True), "baby": dict(B)}, 3, returns=[["adult0"], ["teen", "baby"]])
    add("the same on her mother's return, no role entered", {"adult0": P(age=38), "teen": T(17), "baby": dict(B)}, 3)
    add("the same without school, wages 600", {"adult0": P(age=38), "teen": {"age": 17, WAGE: 7200}, "baby": dict(B)}, 3, wages=[600])
    add("mother, pupil of 18 with full-time school, brother of 8, wages 600, everybody in one marital unit", {"adult0": P(age=40), "kid0": T(18, **{FULL: True}), "kid1": K()}, 3, couples=[("adult0", "kid0", "kid1")], unsure=True)
    return out


def neighbours(year):
    each = lambda v: {f"{year}-{m:02d}": v for m in MONTHS}  # noqa: E731
    return [
        home("couple with two children", "", year, {"adult0": {"age": 35, WAGE: 24000}, "adult1": {"age": 34}, "kid0": {"age": 4}, "kid1": {"age": 9}}, 4, [2000], couples=[("adult0", "adult1")]),
        home("enters every new monthly input", "", year, {"adult0": {"age": 41, COMP: 9000, LUMP: {f"{year}-02": 3000}, HELD: each(50), MONTHLY: each(40)}, "kid0": {"age": 12}}, 2),
        home("pupil and gifts in two years", "", year, {"adult0": {"age": 45, GIFT: {str(year - 1): 900, str(year): 900}}, "kid0": {"age": 16, WAGE: 4800, SCHOOL: True, HOURS: 12}}, 2),
        home("enters every new input for the year", "", year, {"adult0": {"age": 41, COMP: 9000, LUMP: 1200, HELD: 600, MONTHLY: 480}, "kid0": {"age": 12}}, 2),
        home("parent of 17, head entered", "", year, {"teen": {"age": 17, WAGE: 4800, SCHOOL: True, "is_tax_unit_head": True}, "baby": {"age": 1}}, 2),
    ]


def all_homes():
    R.seed(11580202612)
    homes = [random_home(year) for year in (2026, 2025) for _ in range(500)]
    homes += named()
    for i, h in enumerate(homes):
        h["id"] = i
    return homes


def month_homes():
    """Homes around the first months of the three rules: (words, year, people, months to print)."""
    return [
        ("compensation 300 a month in 2024", {"adult0": {"age": 30, COMP: {"2024": 3600}}, "kid0": {"age": 8}}, ["2024-05", "2024-06", "2024-07"], 2024),
        ("pupil of 16 with wages of 600 a month in 2024", {"adult0": {"age": 45}, "kid0": {"age": 16, WAGE: {"2024": 7200}, SCHOOL: {"2024": True}}}, ["2024-05", "2024-06", "2024-07"], 2024),
        ("gifts 40 a month in 2022 and 2023", {"adult0": {"age": 30, GIFT: {"2022": 480, "2023": 480}}, "kid0": {"age": 8}}, ["2022-11", "2022-12"], 2022),
        ("gifts 40 a month in 2022 and 2023", {"adult0": {"age": 30, GIFT: {"2022": 480, "2023": 480}}, "kid0": {"age": 8}}, ["2023-01", "2023-02"], 2023),
        ("compensation, gifts and a pupil's wages in 2015", {"adult0": {"age": 45, COMP: {"2015": 3600}, GIFT: {"2015": 480}}, "kid0": {"age": 16, WAGE: {"2015": 7200}, SCHOOL: {"2015": True}}}, ["2015-01", "2015-12"], 2015),
    ]
