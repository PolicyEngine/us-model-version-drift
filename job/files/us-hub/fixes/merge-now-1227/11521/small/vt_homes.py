"""Made-up Vermont homes for child care aid: facts, entries and the lawful amount of each. Nothing here reads the model.

Facts and entries are kept apart: a mother of 17 can be the baby's parent while no entry says so.
"""

import random

import vt_law

R = random.Random(11521202612)
MONTHS = range(1, 13)
S = "vt_ccfap_child_support_"
WAYS = ("verified", "weekly", "biweekly", "semimonthly", "monthly", "history")


def every(year, value):
    return {f"{year}-{m:02d}": value for m in MONTHS}


def support_entries(year, s):
    """entered: month (in each month), year (once for the year; a monthly amount as the year's total), expense (child_support_expense alone)."""
    if s["entered"] == "expense":
        return {"child_support_expense": round(float(12 * vt_law.support_month(s)), 2)}
    if s["how"] == "history":
        if s["entered"] == "month":
            return {S + "history_total": every(year, s["amount"]), S + "history_months": every(year, s["months"])}
        return {S + "history_total": {str(year): s["amount"]}, S + "history_months": {str(year): s["months"]}}
    name = S + ("verified_monthly" if s["how"] == "verified" else "paid_" + s["how"])
    if s["entered"] == "month":
        return {name: every(year, s["amount"])}
    return {name: {str(year): s["amount"] * (12 if s["how"] in ("verified", "monthly") else 1)}}


def home(kind, year, adults, kids, mark="count", note="", unsure=False, touches=""):
    """adults and kids: age, wages, business, benefit, role (parent, minor mother, grandparent, teen, child, guardian), support, care, extra.
    mark: how parents are marked: count (own_children_in_household), ids, is_parent, status or none. touches: a, b or both, the repair that may move it."""
    people, members, support, care = {}, [], [], []
    everyone = [*adults, *kids]
    minor = next((n for n, p in enumerate(everyone) if p.get("role") == "minor mother"), None)
    parents = [n for n, p in enumerate(everyone) if p.get("role") == "parent"]
    grandparents = [n for n, p in enumerate(everyone) if p.get("role") == "grandparent"]
    babies = [n for n, p in enumerate(everyone) if p.get("role") == "child"]
    for n, p in enumerate(everyone):
        e, role = {"age": p["age"]}, p.get("role")
        if p.get("wages"):
            e["employment_income_before_lsr"] = p["wages"]
        if p.get("business"):
            e["self_employment_income_before_lsr"] = p["business"]
        if p.get("benefit"):
            e["social_security_retirement"] = p["benefit"]
        own = p.get("mark", mark)
        if role in ("parent", "minor mother", "grandparent"):
            count = len(babies) if role == "minor mother" else 1 if role == "grandparent" and minor is not None else 0 if role == "grandparent" else len(kids)
            if own == "count" and count:
                e["own_children_in_household"] = count
            elif own == "is_parent" and count:
                e["is_parent"] = True
            elif own == "status":
                e["vt_ccfap_primary_caretaker_status"] = "PRIMARY_CARETAKER"
        if mark == "ids":
            e["person_id"] = n + 1
            named = []
            if n in babies:
                named = [minor] if minor is not None else parents
            elif role == "minor mother":
                named = grandparents
            elif role == "teen":
                named = parents
            for slot, m in enumerate(named[:2]):
                e[f"parent_{slot + 1}_id"] = m + 1
        if p.get("care"):
            provider, hours = p["care"]
            e.update(pre_subsidy_childcare_expenses=25740, vt_ccfap_provider_type="LICENSED_CENTER" if provider == "center" else "REGISTERED_HOME")
            e.update(childcare_days_per_week=5 if hours == "full" else 3, childcare_hours_per_day=8 if hours == "full" else 7)
            care.append(dict(age=p["age"], provider=provider, hours=hours))
        caretaker = role in ("parent", "minor mother", "guardian")
        if p.get("support"):
            s = p["support"]
            e.update(support_entries(year, s))
            support.append({**s, "caretaker": caretaker})
        e.update(p.get("extra") or {})
        people[f"p{n}"] = e
        members.append(dict(age=p["age"], earned=p.get("wages", 0) + p.get("business", 0), other=p.get("benefit", 0), caretaker=caretaker))
    couple = [f"p{n}" for n, p in enumerate(adults) if p.get("role") == adults[0].get("role")][:2]
    h = dict(kind=kind, note=note, year=year, people=people, couple=couple, members=members, support=support, care=care, unsure=unsure, touches=touches)
    h["law"] = vt_law.year_amount(h)
    return h


def touched(year, adults, kids, mark):
    """Which repair may move a home against the earlier commit. a: only beside a home that enters is_parent. b: also alone, from February 2026."""
    a = b = False
    for p in [*adults, *kids]:
        s, own = p.get("support"), p.get("mark", mark)
        if p.get("role") in ("parent", "minor mother") and own in ("count", "ids"):
            a |= bool(s and s["entered"] != "expense") or (p["age"] < 18 and bool(p.get("wages") or p.get("business")))
        if s and year == 2026 and s["entered"] == "year" and s["how"] in ("weekly", "biweekly", "semimonthly", "history"):
            b |= p.get("role") == "guardian" or own != "none"
    return "a" * a + "b" * b


def pay(how=None, entered=None):
    how = how or R.choices(WAYS, (40, 20, 10, 5, 10, 15))[0]
    entered = entered or R.choices(("month", "year", "expense"), (45, 35, 20))[0]
    a_month = R.randrange(100, 1001, 50)
    if how == "history":
        months = R.choice((3, 6, 12, 12))
        return dict(how=how, entered=entered, amount=a_month * months, months=months)
    return dict(how=how, entered=entered, amount=round(a_month / {"weekly": 4, "biweekly": 2, "semimonthly": 2}.get(how, 1)))


def child(top=13, care=True):
    age = R.choice((0, 1, 1, 2, 3, 4, 5, 7, 9, 11)) if care else R.randrange(5, top)
    return dict(role="child", age=age, care=(R.choices(("center", "home"), (80, 20))[0], R.choices(("full", "part"), (85, 15))[0]) if care else None)


def draw(year, special=None):
    x, kind = R.random(), "ordinary" if special is None else "of the repairs"
    couple = R.random() < 0.55
    mark = R.choices(("count", "ids", "none", "is_parent"), (35, 25, 35, 5))[0] if special is None else R.choice(("count", "ids"))
    wages = R.randrange(30000, 190001, 100) if couple else R.randrange(15000, 110001, 100)
    adults = [dict(role="parent", age=R.randrange(24, 50), wages=wages if not couple else round(wages * R.uniform(0.4, 1), -2))]
    if couple:
        adults.append(dict(role="parent", age=R.randrange(24, 50), wages=wages - adults[0]["wages"]))
    kids = [child(), *([child(care=R.random() < 0.6)] if R.random() < 0.55 else []), *([child(care=False)] if R.random() < 0.15 else [])]
    note, unsure = "parents and children alone", False
    if special == "minor" or (special is None and x < 0.01):
        adults = [dict(role="grandparent", age=R.randrange(36, 56), wages=round(w, -2)) for w in ((wages,) if not couple else (wages * 0.5, wages * 0.5))]
        if special is None:
            mark = R.choices(("count", "ids", "none", "status"), (30, 20, 40, 10))[0]
        kids = [dict(role="minor mother", age=R.choice((16, 17, 17)), wages=R.randrange(2000, 12001, 500)), {**child(), "age": R.choice((0, 1, 1, 2))}]
        note, unsure = f"mother under 18 with wages, marked by {mark}", mark == "none"
    elif special == "support" or (special is None and x < 0.07):
        adults[0]["support"] = pay() if special is None else pay(entered=R.choice(("month", "year")))
        s = adults[0]["support"]
        note = f"support, {s['how']}, entered {s['entered'] if s['entered'] != 'expense' else 'as child_support_expense'}, parent marked by {mark}"
    elif special is None and x < 0.17:
        kids.append(dict(role="teen", age=R.choice((15, 16, 17, 17)), wages=R.randrange(1500, 10001, 500)))
        note = "brother or sister of 15 to 17 with wages"
    elif special is None and x < 0.19:
        kids.append(dict(role="teen", age=18, wages=R.randrange(1500, 10001, 500)))
        note = "brother or sister of 18 with wages"
    elif special is None and x < 0.25:
        adults.append(dict(role="grandparent", age=R.randrange(62, 80), benefit=R.randrange(9000, 24001, 500)))
        note = "grandparent with Social Security"
    return home(kind, year, adults, kids, mark, note, unsure, touched(year, adults, kids, mark))


def named():
    out, C = [], ("center", "full")
    P = lambda w, **k: dict(role="parent", age=k.pop("age", 34), wages=w, **k)  # noqa: E731
    baby, eight = dict(role="child", age=1, care=C), dict(role="child", age=8)
    paid = lambda how, amount, entered, months=None: dict(how=how, amount=amount, entered=entered, months=months)  # noqa: E731
    teen = lambda age, w=0, **k: dict(role="teen", age=age, wages=w, **k)  # noqa: E731

    def add(kind, adults, kids, mark="count", year=2026, **k):
        out.append(home(kind, year, adults, kids, mark, touches=k.pop("touches", touched(year, adults, kids, mark)), **k))

    add("one parent $50,000, children 1 and 8", [P(50000)], [baby, eight])
    add("couple $62,000, child 1", [P(40000), P(22000)], [baby], "none")
    add("couple $62,000, child 1, 16-year-old $6,000", [P(40000), P(22000)], [baby, teen(16, 6000)], "none")
    add("couple $183,000, child 1, 17-year-old $8,000", [P(100000), P(83000)], [baby, teen(17, 8000)], "none")
    add("couple $62,000, child 1, 18-year-old $6,000", [P(40000), P(22000)], [baby, teen(18, 6000)], "none")
    old = lambda **k: [dict(role="grandparent", age=45, wages=45000, **k), dict(role="grandparent", age=44, wages=45000)]  # noqa: E731
    mother = lambda **k: dict(role="minor mother", age=17, wages=8000, **k)  # noqa: E731
    for year in (2026, 2025):
        for mark in ("count", "ids", "status", "is_parent", "none"):
            add(f"grandparents $90,000, mother of 17 with $8,000, baby, marked by {mark}, {year}", old(mark="none"), [mother(), baby], mark, year, unsure=mark == "none")
    add("the same, she by count, the grandparents by count too", old(), [mother(), baby], "count")
    add("the same, she by count, a grandparent enters is_parent", old(mark="is_parent"), [mother(mark="count"), baby], "none", touches="a+")
    add("the same, her sister of 15 with $5,000 too", old(mark="none"), [mother(), baby, teen(15, 5000)], "count")
    add("the same, a father of 17 with $6,000 and a count too", old(mark="none"), [mother(), {**mother(), "wages": 6000}, baby], "count")
    for mark in ("count", "ids", "status", "is_parent", "none"):
        add(f"one parent $48,000, children 1 and 8, $500 a month verified, marked by {mark}", [P(48000, support=paid("verified", 500, "month"))], [baby, eight], mark)
    add("the same, count of 2 and is_parent entered as no", [P(48000, support=paid("verified", 500, "month"), extra={"is_parent": False})], [baby, eight], touches="a+")
    add("the same, $500 a month verified, typed as $6,000 for the year", [P(48000, support=paid("verified", 500, "year"))], [baby, eight])
    add("the same, $6,000 in child_support_expense alone", [P(48000, support=paid("verified", 500, "expense"))], [baby, eight])
    for entered in ("year", "month"):
        for year in (2026, 2025):
            for how, amount, months in (("weekly", 100, None), ("biweekly", 200, None), ("semimonthly", 215, None), ("monthly", 430, None), ("history", 5160, 12), ("history", 1290, 3)):
                add(f"one parent $51,000, children 1 and 8, {how} ${amount:,}{f' over {months} months' if months else ''}, entered by the {entered}, {year}", [P(51000, support=paid(how, amount, entered, months))], [baby, eight], year=year)
    add("one parent $51,000, a guardian pays $100 a week, typed for the year", [P(51000), dict(role="guardian", age=40, support=paid("weekly", 100, "year"), extra={"vt_ccfap_primary_caretaker_status": "PRIMARY_CARETAKER"})], [baby])
    add("one parent $51,000, a grandmother without a mark pays $100 a week, typed for the year", [P(51000), dict(role="grandparent", age=66, support=paid("weekly", 100, "year"))], [baby], "none")
    # limits: 175 percent ($47,810 for three) and 575 percent ($157,090) after support, one dollar above, and 575 percent for four
    for base, name in ((53810, "exactly 175%"), (53811, "$1 above 175%"), (163090, "exactly 575%"), (163091, "$1 above 575%")):
        add(f"one parent ${base:,}, children 1 and 8, history $6,000 over 12 months typed for the year: {name}", [P(base, support=paid("history", 6000, "year", 12))], [baby, eight])
    add("one parent $52,970, children 1 and 8, $100 a week typed for the year: exactly 175%", [P(52970, support=paid("weekly", 100, "year"))], [baby, eight])
    add("one parent $52,972, children 1 and 8, $100 a week typed for the year: $2 above 175%", [P(52972, support=paid("weekly", 100, "year"))], [baby, eight])
    add("one parent $52,973, children 1 and 8, $100 a week typed for the year: $3 above 175%", [P(52973, support=paid("weekly", 100, "year"))], [baby, eight])
    add("couple $189,750.00, child 1, 17-year-old $6,000", [P(100000), P(89750)], [baby, teen(17, 6000)], "none")
    add("couple $189,750.12, child 1, 17-year-old $6,000", [P(100000), P(89750.12)], [baby, teen(17, 6000)], "none")
    for months in (0, 1, 13):
        add(f"one parent $51,000, children 1 and 8, history $430 with {months} months entered, typed for the year", [P(51000, support=paid("history", 430, "year", 1), extra={S + "history_months": {"2026": months}})], [baby, eight])
    return out


def neighbour(year, which, like):
    """Another household before a home: which = is_parent, or 0 to 3 for others. like: the home's support entry, copied in its form."""
    P = lambda w, **k: dict(role="parent", age=39, wages=w, **k)  # noqa: E731
    baby = dict(role="child", age=1, care=("center", "full"))
    if which == "is_parent":
        return home("enters is_parent", year, [P(42000)], [baby], "is_parent")
    if which == 0:
        return home("teenager with wages, counts", year, [P(60000), P(20000)], [baby, dict(role="teen", age=16, wages=4000)], "count")
    if which == 1:
        return home("parent ids, mother of 17", year, [dict(role="grandparent", age=47, wages=52000)], [dict(role="minor mother", age=17, wages=7000), baby], "ids")
    if which == 2:
        return home("caretaker status", year, [P(45000)], [baby], "status")
    s = like or dict(how="verified", amount=300, entered="month")
    return home("pays support", year, [P(47000, support={**s, "amount": 200 * s.get("months", 1) if s["how"] == "history" else 200} if s["how"] != "history" else {**s, "amount": 600})], [baby], "count")


def all_homes():
    R.seed(11521202612)
    homes = [draw(year) for year in (2026, 2025) for _ in range(500)]
    homes += [draw(year, special) for year in (2026, 2025) for special in ("minor", "support") for _ in range(75 if special == "minor" else 125)]
    homes += named()
    for i, h in enumerate(homes):
        h["id"] = i
    return homes
