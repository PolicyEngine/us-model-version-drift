"""Made-up South Dakota homes for cash aid (TANF): facts, entries and the lawful amount of each. Nothing here reads the model.

Facts and entries are kept apart: a pupil can turn 18 while nobody enters monthly ages or a word about school.
"""

import random

import sd_law

R = random.Random(13598202612)
ALL = range(1, 13)


def every(year, value):
    return {f"{year}-{m:02d}": value for m in ALL}


def kid(age0, born=0, pupil=None, wages=0, half=True, monthly=False, says=None, yearly=None, extra=None):
    """age0: age on January 1; born: month of the birthday (0: none this year); pupil: full-time secondary school in each month; monthly: monthly ages entered."""
    return dict(age0=age0, born=born, pupil=pupil or [age0 >= 13] * 12, wages=wages, half=half, monthly=monthly, says=says, yearly=age0 if yearly is None else yearly, extra=extra or {})


def home(kind, year, who, adults, kids, cash=0, savings=None, trust=0, entered=True, support=0, ids="both", note="", unsure=False, extra=None, spm=None):
    """savings: savings interest received in each month; entered: whether sd_tanf_non_trust_interest is entered; ids: 'both' (a parent elsewhere has an id too), 'one' or 'none'."""
    savings, people = savings or {}, {}
    for n, a in enumerate(adults):
        p = {"age": a["age"]}
        if a["wages"]:
            p["employment_income_before_lsr"] = 12 * a["wages"]
        if ids != "none":
            p["person_id"] = n + 1
        if who == "grandmother":
            p["is_grandparent_raising_grandchild"] = True
        if n == 0:
            if cash:
                p["bank_account_assets"] = cash
            if savings or trust:
                p["taxable_interest_income"] = round(sum(savings.values()) + trust, 2)
            if savings and entered:
                p["sd_tanf_non_trust_interest"] = {f"{year}-{m:02d}": v for m, v in savings.items()}
            if support:
                p["sd_tanf_child_support_received"] = every(year, support)
            p.update(extra or {})
        people[f"adult{n}"] = p
    for n, k in enumerate(kids):
        p = {"age": k["yearly"]}
        if ids != "none":
            p["person_id"] = 11 + n
            if who != "grandmother":
                p["parent_1_id"] = 1
                if len(adults) > 1 or ids == "both":
                    p["parent_2_id"] = 2 if len(adults) > 1 else 90
        if k["monthly"]:
            p["monthly_age"] = {f"{year}-{m:02d}": sd_law.age_in(k, m) for m in ALL}
        if k["says"] == "school":
            p["is_in_secondary_school"] = True
        elif k["says"]:
            p["sd_tanf_secondary_attendance"] = k["says"]
        if k["wages"]:
            p["employment_income_before_lsr"] = 12 * k["wages"]
        people[f"kid{n}"] = {**p, **k["extra"]}
    h = dict(kind=kind, note=note, year=year, who=who, adults=adults, kids=kids, cash=cash, trust=trust, support=support, people=people, spm=spm or {}, unsure=unsure)
    h["law"], h["paid"] = sd_law.year(h)
    return h


def in_school(born):
    """Full-time secondary school in each month of the year in which a pupil turns 18."""
    x = R.random()
    if x < 0.12:
        return [False] * 12
    if born >= 9:
        return [True] * 12 if x < 0.9 else [m < 6 for m in ALL]
    return [m < 6 for m in ALL] if x < 0.88 else [True] * 12


def savings_draw(year):
    total = R.randrange(5, 91) if R.random() < 0.67 else R.randrange(100, 3001, 20)
    when = R.choice([(12,), (12,), (3, 6, 9, 12), (6, 12), (R.randrange(1, 13),), tuple(ALL)])
    return {m: round(total / len(when), 2) for m in when}, "in every month" if len(when) == 12 else "uneven"


def random_home(year):
    draw = R.random()
    wages = lambda: 0 if R.random() < 0.55 else R.randrange(100, 1201, 50)  # noqa: E731
    who = R.choices(("parent", "couple", "grandmother"), (70, 22, 8))[0]
    adults = [dict(age=R.randrange(58, 70) if who == "grandmother" else R.randrange(35, 56), wages=wages() if who != "grandmother" else 0)]
    if who == "couple":
        adults.append(dict(age=R.randrange(35, 56), wages=0))
    ids = "none" if who == "grandmother" else R.choice(("both", "one", "none"))
    small = lambda n, top=17: [kid(R.randrange(0, top)) for _ in range(n)]  # noqa: E731
    k = dict(cash=R.choice((0, 0, 0, 100, 500, 1500, 2600)), support=0 if R.random() < 0.75 else R.randrange(20, 301, 10), ids=ids)
    if draw < 0.60:
        kids, note = small(R.choice((1, 1, 1, 2, 2, 3))), "children under 17, yearly ages"
        x = R.random()
        if x < 0.12:
            born = R.randrange(1, 13)
            kids[0], note = kid(17, born, in_school(born)), "turns 18, only the yearly age"
        elif x < 0.17:
            full = R.random() < 0.8
            kids[0], note = kid(18, 0, [full] * 12, says="school" if full else None), "18, yearly age, school flag alone" if full else "18, yearly age, out of school"
        if R.random() < 0.3:
            k.update(savings=savings_draw(year)[0], entered=False)
            note += ", interest without its source"
    elif draw < 0.80:
        born = R.randrange(1, 13)
        pupil = in_school(born)
        at_18 = any(pupil[born - 1:])
        x = R.random()
        says = None if x < 0.65 else (R.choice(("school", "school", "FULL_TIME")) if at_18 else "NOT_FULL_TIME")
        grown = kid(17, born, pupil, monthly=True, says=says, yearly=17 if R.random() < 0.8 else 18)
        kids = [grown, *(small(R.choice((1, 2))) if R.random() < 0.4 else [])]
        note = f"turns 18 by monthly ages, {'September to December' if born > 8 else 'January to August'}, school: {'nothing entered' if says is None else says}"
        k["unsure"] = says is None
    elif draw < 0.84:
        born = R.randrange(1, 13)
        full = R.random() < 0.85
        grown = kid(18, born, [full] * 12, monthly=True, says="FULL_TIME" if full else "NOT_FULL_TIME")
        kids = [grown, *(small(1) if R.random() < 0.3 else [])]
        note = "turns 19 by monthly ages, school entered"
    elif draw < 0.86:
        kids, note = [kid(18, 0, [True] * 12, says="FULL_TIME")], "18, yearly age, FULL_TIME alone"
    else:
        kids = small(R.choice((1, 1, 2, 3)))
        savings, when = savings_draw(year)
        k["savings"] = savings
        if R.random() < 0.25:
            k["trust"] = R.randrange(60, 1201, 60)
        note = f"savings interest entered, {when}" + (", and trust interest" if k.get("trust") else "")
    return home("random", year, who, adults, kids, note=note, **k)


def named():
    out = []
    P = lambda w=0, age=35: dict(age=age, wages=w)  # noqa: E731
    out_of_school, spring, always = [False] * 12, [m < 6 for m in ALL], [True] * 12
    half_time = lambda y: {"sd_tanf_meets_child_dependency_conditions": every(y, True), "sd_tanf_school_attendance": every(y, "AT_LEAST_HALF_TIME")}  # noqa: E731

    def add(kind, adults, kids, year=2026, who=None, **k):
        out.append(home(kind, year, who or ("couple" if len(adults) > 1 else "parent"), adults, kids, **{"ids": "one", **k}))

    add("parent, child of 8", [P()], [kid(8)])
    add("parent, child of 8, $400 of wages a month", [P(400)], [kid(8)])
    add("couple, children of 8 and 10", [P(), P()], [kid(8), kid(10)])
    for born in ALL:
        add(f"only child turns 18 in month {born}, out of school, nothing entered about school", [P()], [kid(17, born, out_of_school, monthly=True)], unsure=True)
        if born > 8:
            add(f"only child turns 18 in month {born}, full-time pupil, nothing entered about school", [P()], [kid(17, born, always, monthly=True)], unsure=True)
        add(f"only child turns 18 in month {born}, full-time pupil, is_in_secondary_school entered", [P()], [kid(17, born, always, monthly=True, says="school")])
        add(f"full-time pupil turns 19 in month {born}, FULL_TIME", [P()], [kid(18, born, always, monthly=True, says="FULL_TIME")])
    add("turns 18 in November, pupil, the yearly age entered as 18, is_in_secondary_school", [P()], [kid(17, 11, always, monthly=True, says="school", yearly=18)])
    add("turns 18 in November, pupil, the yearly age entered as 18, FULL_TIME", [P()], [kid(17, 11, always, monthly=True, says="FULL_TIME", yearly=18)])
    add("two parents, pupil turns 18 in September, nothing entered about school", [P(), P()], [kid(17, 9, always, monthly=True)], unsure=True)
    add("two parents, only child turns 18 in July, out of school", [P(), P()], [kid(17, 7, spring, monthly=True)], unsure=True)
    add("turns 18 in July, out of school, brother of 8", [P()], [kid(17, 7, out_of_school, monthly=True), kid(8)])
    add("the same, half-time pupil with $400 of wages a month until June (the corrected case)", [P()], [kid(17, 7, out_of_school, wages=400, monthly=True, extra=half_time(2026)), kid(8)])
    add("the same, independent living entered by hand (the case before the correction)", [P()], [kid(17, 7, out_of_school, wages=400, monthly=True, extra=half_time(2026)), kid(8)], spm={"sd_tanf_is_shared_living": every(2026, False)})
    add("the same in 2025", [P()], [kid(17, 7, out_of_school, wages=400, monthly=True, extra=half_time(2025)), kid(8)], year=2025)
    add("turns 18 in July, half-time pupil with $400 of wages a month", [P()], [kid(17, 7, out_of_school, wages=400, monthly=True, extra=half_time(2026))])
    add("grandmother of 67, only grandchild turns 18 in July", [P(age=67)], [kid(17, 7, spring, monthly=True)], who="grandmother", ids="none", unsure=True)
    add("pupil of 18, yearly age, only FULL_TIME", [P()], [kid(18, says="FULL_TIME")])
    add("18, yearly age, NOT_FULL_TIME", [P()], [kid(18, pupil=out_of_school, says="NOT_FULL_TIME")])
    add("pupil of 18, yearly age, both flags entered for everybody", [P()], [kid(18, says="school", extra={"is_full_time_student": True})], extra={"is_full_time_student": False})
    add("18, both flags and NOT_FULL_TIME", [P()], [kid(18, pupil=out_of_school, says="NOT_FULL_TIME", extra={"is_in_secondary_school": True, "is_full_time_student": True})], extra={"is_full_time_student": False})
    add("child of 17, yearly age alone", [P()], [kid(17)])
    add("$1,440 of savings interest in December, support of $120 a month", [P()], [kid(8)], savings={12: 1440}, support=120)
    add("$300 of savings interest in March, June, September, December", [P()], [kid(8)], savings={3: 300, 6: 300, 9: 300, 12: 300})
    add("$1,440 of savings interest in December and $960 from a trust", [P()], [kid(8)], savings={12: 1440}, trust=960)
    for amount in (99.99, 100, 100.01):
        add(f"$1,200 of interest, ${amount:,.2f} of it from savings in July", [P()], [kid(8)], savings={7: amount}, trust=1200 - amount)
    add("$1,000 of savings interest in December", [P()], [kid(8)], savings={12: 1000})
    add("$1,200 of savings interest, no source entered", [P()], [kid(8)], savings={12: 1200}, entered=False)
    add("turns 18 in July, out of school, $1,200 of savings interest in December", [P()], [kid(17, 7, out_of_school, monthly=True)], savings={12: 1200}, unsure=True)
    return out


def neighbours(year):
    P = lambda w=0: dict(age=40, wages=w)  # noqa: E731
    return [
        home("pupil turns 18 in March, monthly ages, NOT_FULL_TIME", year, "parent", [P()], [kid(17, 3, [False] * 12, monthly=True, says="NOT_FULL_TIME")]),
        home("savings interest in all months but uneven, support", year, "couple", [P(), P(300)], [kid(5), kid(9)], savings={m: 10 * m for m in ALL}, support=50),
        home("couple without ids", year, "couple", [P(500), P()], [kid(4)], ids="none"),
        home("savings interest in December alone", year, "parent", [P()], [kid(8)], savings={12: 1200}),
    ]


def all_homes():
    R.seed(13598202612)
    homes = [random_home(year) for year in (2026, 2025) for _ in range(500)]
    homes += named()
    for i, h in enumerate(homes):
        h["id"] = i
    return homes
