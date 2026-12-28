"""Made-up New Mexico homes for cash aid (New Mexico Works), with facts, entries and the lawful amount of each. Nothing here reads the model.

Facts and entries are kept apart: somebody can finish school in May and enter only the general school entry for the year.
The shares are made up: about nine in ten homes leave every new entry blank.
"""

import random

import nm_law

R = random.Random(1146820261228)
MONTHS = range(1, 13)
ABSENT = "absent"


def home(kind, year, people, kids, carers, note="", family=None, returns=None, units=None, couples=(), caretaker=True, cash=0, land=0, spm=None, unsure=False, houses=None, **facts):
    """people: {name: entries}; "parents" in the entries names co-residents or ABSENT. family: the unit that is measured (default: everybody). returns, units, houses: lists of names."""
    names = list(people)
    family = family or names
    h = dict(kind=kind, note=note, year=year, people=people, kids=kids, carers=carers, caretaker=caretaker, cash=cash, land=land, spm=spm or {}, unsure=unsure, couples=couples, **facts)
    h["returns"], h["houses"] = returns or [names], houses or [names]
    h["units"] = [family] + (units or [])
    if land:
        h["spm"] = {**h["spm"], "nm_works_available_real_estate_equity": land}
    if cash and not h.get("family_cash"):
        people[names[0]]["bank_account_assets"] = cash
    h["law"] = nm_law.year(h)
    return h


def adult(age, wages=0, **entries):
    return {"age": age, **({"employment_income": wages * 12} if wages else {}), **entries}


def by_month(year, value):
    return {f"{year}-{m:02d}": value(m) for m in MONTHS}


SCHOOL = {"is_in_secondary_school": True}
NEW = "nm_works_high_school_enrolled"


def pregnancy(year, due, style):
    if style == "only":
        return {"is_pregnant": True}
    month = lambda m: max(9 - (due - m), 1) if m <= due and due - m < 9 else 0  # noqa: E731
    return {"is_pregnant": True, "current_pregnancy_month": by_month(year, month), "nm_works_pregnancy_medically_verified": True, "nm_works_unborn_child_eligible": True}


def small(n):
    return [R.randrange(0, 18) for _ in range(n)]


def random_home(year):
    draw = R.random() * 100
    pay = lambda: 0 if R.random() < 0.5 else R.randrange(100, 1451, 50)  # noqa: E731
    cash = 0 if R.random() < 0.8 else R.randrange(100, 3001, 100)
    first, second = pay(), 0 if R.random() < 0.6 else pay()
    kid = lambda age: ({"age": age}, {"age": age})  # noqa: E731
    if draw < 45:
        kids = [kid(a) for a in small(R.choice((1, 1, 2, 2, 3)))]
        return home("random", year, {"parent": adult(R.randrange(20, 50), first), **{f"kid{i}": e for i, (e, _) in enumerate(kids)}}, [f for _, f in kids], [dict(wages=first)], "one parent, children under 18", cash=cash)
    if draw < 60:
        kids = [kid(a) for a in small(R.choice((1, 2, 2, 3)))]
        return home("random", year, {"parent": adult(R.randrange(22, 50), first), "parent2": adult(R.randrange(22, 50), second), **{f"kid{i}": e for i, (e, _) in enumerate(kids)}}, [f for _, f in kids], [dict(wages=first), dict(wages=second)], "couple, children under 18", couples=[("parent", "parent2")], cash=cash)
    if draw < 64:
        return home("random", year, {"grandparent": adult(R.randrange(50, 75), first), "kid0": {"age": (a := R.randrange(0, 18))}}, [dict(age=a)], [dict(wages=first)], "grandparent alone raises the child", cash=cash)
    if draw < 68:
        return home("random", year, {"parent": adult(R.randrange(20, 40), first), "kid0": {"age": (a := R.randrange(0, 18))}, "grandparent": adult(R.randrange(55, 75))}, [dict(age=a)], [dict(wages=first)], "parent and child with a grandparent", returns=[["parent", "kid0"], ["grandparent"]], cash=cash)
    if draw < 76:
        last, style = R.choice((5, 6, 12)), R.random()
        trade = R.random() < 0.05
        entries = {"age": 18, **SCHOOL}
        if style < 0.1:
            entries[NEW] = False if trade else by_month(year, lambda m: m <= last)
        pair = R.random() < 0.3
        people = {"parent": adult(R.randrange(36, 58), first), "pupil": entries}
        if pair:
            people["parent2"] = adult(R.randrange(36, 58), second)
        note = "pupil of 18, " + ("vocational training" if trade else {5: "until May", 6: "until June", 12: "all year"}[last]) + (", both school entries" if style < 0.1 else ", general school entry only")
        return home("random", year, people, [dict(age=18, school=0 if trade else last)], [dict(wages=first)] + ([dict(wages=second)] if pair else []), note, couples=[("parent", "parent2")] if pair else (), cash=cash, unsure=style >= 0.1 and last != 12 or trade)
    if draw < 86:
        due, style = R.randrange(1, 21), "all" if R.random() < 0.2 else "only"
        partner = R.random() < 0.4
        fact = partner and R.random() < 0.85
        says = fact and style == "all" and R.random() < 0.8
        people = {"mother": adult(R.randrange(18, 42), first, **pregnancy(year, due, style))}
        if partner:
            people["partner"] = adult(R.randrange(18, 45), second, **({"nm_works_is_unborn_child_father": True} if says else {}))
        note = "pregnant, " + ("with a partner" if partner else "alone") + (", only is_pregnant" if style == "only" else ", all entries" + (", father not entered" if fact and not says else ""))
        return home("random", year, people, [], [dict(wages=first)], note, returns=[[p] for p in people], due=due, father=dict(wages=second) if fact else None, cash=cash, unsure=style == "only" or fact and not says)
    if draw < 91:
        kids = [kid(a) for a in small(R.choice((1, 1, 2)))]
        names = [f"kid{i}" for i in range(len(kids))]
        return home("random", year, {"parent": adult(R.randrange(20, 45), first), "parent2": adult(R.randrange(20, 45), second), **{f"kid{i}": e for i, (e, _) in enumerate(kids)}}, [f for _, f in kids], [dict(wages=first), dict(wages=second)], "two unmarried parents, a return each", returns=[["parent", *names], ["parent2"]], cash=cash)
    a = R.randrange(0, 18)
    P, K, F = adult(R.randrange(24, 50), first), {"age": a}, [dict(age=a)]
    if draw < 93:
        return home("random", year, {"parent": P, "kid0": K}, F, [dict(wages=first)], "land entered", land=R.randrange(500, 6001, 100), cash=cash)
    if draw < 95:
        return home("random", year, {"parent": P, "kid0": {**K, "parents": ["parent"] + ([ABSENT] if R.random() < 0.5 else [])}}, F, [dict(wages=first)], "id of the parent at home", cash=cash)
    if draw < 96:
        return home("random", year, {"grandparent": adult(R.randrange(50, 75), first), "kid0": {**K, "parents": [ABSENT]}}, F, [dict(wages=first)], "grandparent, id of the absent parent", cash=cash)
    if draw < 97:
        return home("random", year, {"parent": P, "kid0": {**K, "parents": [ABSENT]}}, F, [dict(wages=first)], "parent without id, id of the absent parent", cash=cash)
    if draw < 98:
        full = R.random() < 0.5
        return home("random", year, {"parent": adult(R.randrange(40, 60), first), "pupil": {"age": 20, "parents": ["parent"], **SCHOOL, **({NEW: True} if full else {}), "nm_works_receives_special_education": True, "has_individualized_education_program": True}}, [dict(age=20, school=12, special=True)], [dict(wages=first)], "pupil of 20 in special education", cash=cash)
    if draw < 98.5:
        return home("random", year, {"mother": adult(17), "kid0": {"age": 1}}, [dict(age=1)], [dict(wages=0)], "mother of 17 and her child alone", caretaker=False)
    if draw < 99:
        return home("random", year, {"parent": P, "kid0": K, "relative": adult(70)}, F, [dict(wages=first)], "relative on the return, in another unit", family=["parent", "kid0"], units=[["relative"]], roles=dict(parent="HEAD", kid0="DEPENDENT", relative="DEPENDENT"), cash=cash)
    if draw < 99.5:
        return home("random", year, {"parent": P, "kid0": K, "elsewhere": adult(40, 2000)}, F, [dict(wages=first)], "child on the other parent's return", family=["parent", "kid0"], units=[["elsewhere"]], returns=[["elsewhere", "kid0"], ["parent"]], houses=[["parent", "kid0"], ["elsewhere"]], cash=cash)
    return home("random", year, {"parent": P, "kid0": K}, F, [dict(wages=first)], "child on a return of its own", returns=[["parent"], ["kid0"]], cash=cash)


def named(year=2026):
    out = []
    one = [dict(wages=0)]

    def add(kind, people, kids, carers=one, **k):
        out.append(home(kind, k.pop("year", year), people, kids, carers, **k))

    fam = lambda age, **e: {"parent": adult(45), "kid0": {"age": age, **e}}  # noqa: E731
    add("parent of 35, child of 5", {"parent": adult(35), "kid0": {"age": 5}}, [dict(age=5)])
    add("parent, $1,000 a month, children of 5 and 9", {"parent": adult(35, 1000), "kid0": {"age": 5}, "kid1": {"age": 9}}, [dict(age=5), dict(age=9)], [dict(wages=1000)])
    add("couple, child of 5", {"parent": adult(35), "parent2": adult(33), "kid0": {"age": 5}}, [dict(age=5)], [dict(wages=0)] * 2, couples=[("parent", "parent2")])
    for y in (2025, 2026):
        add(f"pupil of 18, general entry only, school all year, {y}", fam(18, **SCHOOL), [dict(age=18, school=12)], year=y)
    add("pupil of 18, general entry only, school until May", fam(18, **SCHOOL), [dict(age=18, school=5)], unsure=True)
    add("pupil of 18, general entry only, school until June", fam(18, **SCHOOL), [dict(age=18, school=6)], unsure=True)
    add("pupil of 18, until May, both entries by month", fam(18, **SCHOOL, **{NEW: by_month(year, lambda m: m <= 5)}), [dict(age=18, school=5)])
    add("pupil of 18, new entry true", fam(18, **{NEW: True}), [dict(age=18, school=12)])
    add("pupil of 18, new entry -1", fam(18, **SCHOOL, **{NEW: -1}), [dict(age=18, school=12)])
    add("trade pupil of 18, general entry only", fam(18, **SCHOOL), [dict(age=18, school=0)], unsure=True)
    add("trade pupil of 18, new entry false", fam(18, **SCHOOL, **{NEW: False}), [dict(age=18, school=0)])
    add("18 and not at school", fam(18), [dict(age=18)])
    add("pupil of 17, general entry", fam(17, **SCHOOL), [dict(age=17)])
    add("pupil of 18 and a child of 10, general entry", {**fam(18, **SCHOOL), "kid1": {"age": 10}}, [dict(age=18, school=12), dict(age=10)])
    add("pupil of 19 all year, general entry", fam(19, **SCHOOL, parents=["parent"]), [dict(age=19, school=12)])
    ages = lambda turns, when: {**by_month(year, lambda m: turns if m >= when else turns - 1), **({f"{year - 1}-12": turns - 1} if when == 1 else {})}  # noqa: E731
    for turns, when, special in ((18, 6, False), (19, 6, False), (19, 1, False), (19, 12, False), (22, 6, True)):
        for new in (False, True):
            extra = {"nm_works_receives_special_education": True, "has_individualized_education_program": True} if special else {}
            add(f"pupil who turns {turns} in month {when}, {'both entries' if new else 'general entry only'}", {"parent": adult(45, monthly_age=by_month(year, lambda m: 45)), "kid0": {"age": turns, "monthly_age": ages(turns, when), "parents": ["parent"], **SCHOOL, **({NEW: True} if new else {}), **extra}}, [dict(age=turns, birthday=(turns, when), school=12, special=special)])
    SP = {"nm_works_receives_special_education": True, "has_individualized_education_program": True}
    for age in (20, 21, 22):
        add(f"pupil of {age}, special education, general school entry only", fam(age, parents=["parent"], **SCHOOL, **SP), [dict(age=age, school=12, special=True)])
    add("pupil of 20, special education, no school entry", fam(20, parents=["parent"], **SP), [dict(age=20, school=0, special=True)])
    G, K5, F5 = adult(63), {"age": 5}, [dict(age=5)]
    add("grandmother, child of 5, no ids", {"grandmother": dict(G), "kid0": dict(K5)}, F5)
    add("grandmother, child of 5, id of the absent mother", {"grandmother": dict(G), "kid0": {**K5, "parents": [ABSENT]}}, F5)
    add("grandmother, children of 5 and 7, each with the absent mother's id", {"grandmother": dict(G), "kid0": {**K5, "parents": [ABSENT]}, "kid1": {"age": 7, "parents": [ABSENT]}}, [dict(age=5), dict(age=7)])
    add("father without id, id of the absent mother", {"father": adult(35), "kid0": {**K5, "parents": [ABSENT]}}, F5)
    add("father with id, id of the absent mother too", {"father": adult(35), "kid0": {**K5, "parents": [ABSENT, "father"]}}, F5)
    add("unrelated adult entered as unrelated, id of the absent mother", {"adult": adult(63), "kid0": {**K5, "parents": [ABSENT], "is_related_to_head_or_spouse": False}}, F5, caretaker=False)
    add("unrelated adult not entered as such, id of the absent mother", {"adult": adult(63), "kid0": {**K5, "parents": [ABSENT]}}, F5, caretaker=False, unsure=True)
    add("grandmother, id of the absent mother, caretaker entered", {"grandmother": dict(G), "kid0": {**K5, "parents": [ABSENT], "nm_works_has_qualifying_caretaker": True}}, F5)
    add("unrelated adult, caretaker entered as no", {"adult": adult(63), "kid0": {**K5, "nm_works_has_qualifying_caretaker": False}}, F5, caretaker=False)
    split = dict(family=["parent", "kid0"], units=[["relative"]], roles=dict(parent="HEAD", kid0="DEPENDENT", relative="DEPENDENT"))
    add("relative of 70 on the return, in another unit", {"parent": adult(35), "kid0": dict(K5), "relative": adult(70)}, F5, **split)
    add("the same, one unit entered (law counts parent and child)", {"parent": adult(35), "kid0": dict(K5), "relative": adult(70)}, F5, roles=split["roles"])
    away = dict(units=[["elsewhere"]], returns=[["elsewhere", "kid0"], ["parent"]], houses=[["parent", "kid0"], ["elsewhere"]], family=["parent", "kid0"])
    add("child on the return of the father, who lives elsewhere", {"parent": adult(35), "kid0": dict(K5), "elsewhere": adult(40)}, F5, **away)
    add("the same, but an unrelated adult raises the child", {"parent": adult(35), "kid0": dict(K5), "elsewhere": adult(40)}, F5, caretaker=False, unsure=True, **away)
    add("two unmarried parents, a return each", {"parent": adult(35), "parent2": adult(33), "kid0": dict(K5)}, F5, [dict(wages=0)] * 2, returns=[["parent", "kid0"], ["parent2"]])
    add("child on a return of its own, no id", {"parent": adult(35), "kid0": dict(K5)}, F5, returns=[["parent"], ["kid0"]])
    add("child on a return of its own, parent's id", {"parent": adult(35), "kid0": {**K5, "parents": ["parent"]}}, F5, returns=[["parent"], ["kid0"]])
    W16 = {"age": 16, "employment_income": 1200}
    add("child of 16 with $100 a month of pay, one return", {"parent": adult(45), "kid0": dict(W16)}, [dict(age=16)])
    add("child of 16 with $100 a month of pay, a return of its own, no id", {"parent": adult(45), "kid0": dict(W16)}, [dict(age=16)], returns=[["parent"], ["kid0"]])
    add("child of 16 with $100 a month of pay, a return of its own, parent's id", {"parent": adult(45), "kid0": {**W16, "parents": ["parent"]}}, [dict(age=16)], returns=[["parent"], ["kid0"]])
    for age in (17, 18, 19):
        add(f"mother of {age} and her child of 1, no other adult", {"mother": adult(age), "kid0": {"age": 1}}, [dict(age=1)], caretaker=age >= 18)
    add("mother of 17, her child of 1 and the grandmother, two returns", {"mother": adult(17), "kid0": {"age": 1}, "grandmother": adult(45)}, [dict(age=1), dict(age=17)], returns=[["mother", "kid0"], ["grandmother"]])
    add("child of 5 alone", {"kid0": dict(K5)}, F5, caretaker=False)
    preg = lambda style, **e: {"mother": adult(28, **pregnancy(year, 12, style), **e)}  # noqa: E731
    add("pregnant, alone, born in December, only is_pregnant", preg("only"), [], due=12, unsure=True)
    add("pregnant, alone, born in December, all entries", preg("all"), [], due=12)
    add("pregnant with the father, all entries", {**preg("all"), "father": adult(30, nm_works_is_unborn_child_father=True)}, [], returns=[["mother"], ["father"]], due=12, father=dict(wages=0))
    add("pregnant with the father, who isn't entered as such", {**preg("all"), "father": adult(30)}, [], returns=[["mother"], ["father"]], due=12, father=dict(wages=0), unsure=True)
    add("pregnant, father with $2,000 a month not entered as such", {**preg("all"), "father": adult(30, 2000)}, [], returns=[["mother"], ["father"]], due=12, father=dict(wages=2000), unsure=True)
    add("pregnant, $2,000 of cash entered for the family, beside a roommate", {**preg("all"), "roommate": adult(30)}, [], returns=[["mother"], ["roommate"]], due=12, cash=2000, family_cash=True, spm={"spm_unit_cash_assets": 2000}, unsure=True)
    for lot in (1999.99, 2000, 2000.01):
        add(f"parent, child of 5, lot of ${lot:,.2f}", {"parent": adult(35), "kid0": dict(K5)}, F5, land=lot)
    for cash in (1499.99, 1500, 1500.01):
        add(f"parent, child of 5, cash of ${cash:,.2f}", {"parent": adult(35), "kid0": dict(K5)}, F5, cash=cash)
    for wages in (500, 1000):
        for role in (False, True):
            add(f"parent with ${wages:,} a month, pupil of 20 in special education{', roles entered' if role else ''}", {"parent": adult(45, wages), "kid0": {"age": 20, "parents": ["parent"], **SCHOOL, **SP}}, [dict(age=20, school=12, special=True)], [dict(wages=wages)], **(dict(roles=dict(parent="HEAD", kid0="DEPENDENT")) if role else {}))
    add("adult of 30 without children", {"adult": adult(30)}, [])
    for due, month in ((15, 6), (14, 7)):
        add(f"pregnant, alone, month {month} in December, all entries", {"mother": adult(28, **pregnancy(year, due, "all"))}, [], due=due)
    for entry, what in (("nm_works_pregnancy_medically_verified", "medical report entered as no"), ("nm_works_unborn_child_eligible", "unborn child entered as not eligible")):
        add(f"pregnant, alone, born in December, {what}", {"mother": adult(28, **{**pregnancy(year, 12, "all"), entry: False})}, [], due=12, verified=False)
    add("pregnant without a qualifying status, all entries, beside a citizen roommate", {**preg("all", immigration_status="UNDOCUMENTED"), "roommate": adult(30)}, [], returns=[["mother"], ["roommate"]], due=12, verified=False)
    add("pregnant, all entries, with her child of 5", {**preg("all"), "kid0": dict(K5)}, F5, due=12)
    return out


def neighbours(year):
    one = [dict(wages=0)]
    return [
        home("parent and trade pupil, new entry false", year, {"parent": adult(45), "kid0": {"age": 18, **SCHOOL, NEW: False}}, [dict(age=18)], one),
        home("parent and pupil, new entry by month", year, {"parent": adult(45), "kid0": {"age": 18, NEW: by_month(year, lambda m: m <= 6)}}, [dict(age=18, school=6)], one),
        home("parent and child with ids", year, {"parent": adult(35), "kid0": {"age": 5, "parents": ["parent", ABSENT]}}, [dict(age=5)], one),
        home("pregnant, all entries", year, {"mother": adult(28, 200, **pregnancy(year, 6, "all"))}, [], [dict(wages=200)], due=6),
    ]


def all_homes():
    R.seed(1146820261228)
    homes = [random_home(year) for year in (2026, 2025) for _ in range(500)]
    homes += named()
    for i, h in enumerate(homes):
        h["id"] = i
    return homes
