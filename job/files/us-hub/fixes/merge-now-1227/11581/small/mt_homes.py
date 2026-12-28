"""Made-up Maine homes for cash aid (TANF), with facts, entries and the lawful amount of each. Nothing here reads the model.

Facts and entries are kept apart: somebody can be a part-time pupil and enter only the school entry.
"""

import datetime
import random

import mt_law

R = random.Random(11581202612)
DAY = datetime.timedelta(days=1)
ISO = datetime.date.isoformat


def month_of_pregnancy(first, due):
    """The month of a pregnancy of 280 days on the first of a calendar month; 0 before it and after the birth."""
    day = 280 - (due - first).days
    return 0 if due < first or day < 0 else min(int(day // 30.44) + 1, 10)


def firsts(year):
    return [datetime.date(year, m, 1) for m in range(1, 13)]


def home(kind, year, adults, kids, cash=0, equity=0, property_kind="", counted=None, note="", unsure=False, relation="parent", returns=1, groups=None, single=False):
    """adults: dicts age, wages, pregnant (due date or None), style, months, receipt, legal, extra. kids: age, pupil, full, says ('nothing', 'school', 'both', 'part'), extra."""
    people, spm = {}, {}
    for n, a in enumerate(adults):
        p = {"age": a["age"]}
        if a.get("wages"):
            p["employment_income"] = a["wages"]
        if n == 0 and cash:
            p["bank_account_assets"] = cash
        if not a.get("legal", True):
            p["immigration_status"] = "UNDOCUMENTED"
        due, style = a.get("due"), a.get("style", "only")
        if due or a.get("pregnant"):
            p["is_pregnant"] = True
        if style == "year":
            p["me_tanf_expected_delivery_date"] = {str(year): ISO(due)}
        elif style == "months":
            p["me_tanf_expected_delivery_date"] = {f"{year}-{m:02d}": ISO(due) for m in range(1, 13)}
        elif style == "january":
            p["me_tanf_expected_delivery_date"] = {f"{year}-01": ISO(due)}
        elif style == "month each":
            p["current_pregnancy_month"] = {f"{year}-{f.month:02d}": month_of_pregnancy(f, due) for f in firsts(year)}
        elif style in ("january month", "year month"):
            month = month_of_pregnancy(firsts(year)[0], due)
            if month:
                p["current_pregnancy_month"] = {f"{year}-01" if style == "january month" else str(year): month}
        elif style == "one month":
            months = {f"{year}-{f.month:02d}": month_of_pregnancy(f, due) for f in firsts(year)}
            months = {k: v for k, v in months.items() if v}
            if months:
                k = R.choice(sorted(months))
                p["current_pregnancy_month"] = {k: months[k]}
        elif style == "given":
            p["current_pregnancy_month"] = a["months"]
        elif style == "date given":
            p["me_tanf_expected_delivery_date"] = {k: ISO(due) for k in a["dates"]}
        if a.get("receipt"):
            spm["me_tanf_benefit_receipt_date"] = a["receipt"]
        people[f"adult{n}"] = {**p, **a.get("extra", {})}
    for n, k in enumerate(kids):
        p = {"age": k["age"]}
        says = k.get("says", "nothing")
        if says != "nothing":
            p["is_in_secondary_school"] = True
        if says == "both":
            p["is_full_time_student"] = True
        if says == "part":
            p["is_full_time_student"] = False
        if not k.get("legal", True):
            p["immigration_status"] = "UNDOCUMENTED"
        if k.get("due"):
            p["is_pregnant"] = True
        if k.get("dated"):
            p["me_tanf_expected_delivery_date"] = {str(year): ISO(k["due"])}
        people[f"kid{n}"] = {**p, **k.get("extra", {})}
    if counted is not None:
        spm["me_tanf_countable_real_estate_equity"] = {str(year): counted}
    h = dict(kind=kind, note=note, year=year, adults=adults, kids=kids, cash=cash, equity=equity, property_kind=property_kind, people=people, spm=spm, unsure=unsure, relation=relation, returns=returns, groups=groups, single=single)
    h["law"], h["manual"] = mt_law.year(h, 90), mt_law.year(h, 128)
    return h


def pupil(age, full, says):
    return dict(age=age, pupil=True, full=full, says=says)


def child(age):
    return dict(age=age)


def random_home(year):
    draw = R.random()
    wages = lambda: 0 if R.random() < 0.5 else 12 * R.randrange(200, 3001, 50)  # noqa: E731
    pair = R.random() < 0.3
    adults = [dict(age=R.randrange(24, 56), wages=wages())]
    if pair:
        adults.append(dict(age=R.randrange(24, 56), wages=0 if R.random() < 0.6 else wages()))
    kids, note, unsure = [], "parents and children", False
    relation, returns = "parent", 1
    small = lambda n: [child(R.randrange(0, 18)) for _ in range(n)]  # noqa: E731
    if draw < 0.66:
        kids = small(R.choice((1, 1, 1, 2, 2, 3)))
    elif draw < 0.78:
        full = R.random() < 0.85
        says = "school" if R.random() < 0.75 else "both" if full else "part"
        kids, note = [pupil(18, full, says), *small(R.choice((0, 0, 1)))], "pupil of 18"
        unsure = not full
    elif draw < 0.79:
        adults, note = [dict(age=18, wages=0, extra={"is_in_secondary_school": True})], "pupil of 18 who lives alone"
    elif draw < 0.83:
        full, where, age = R.random() < 0.85, R.random(), R.randrange(19, 22)
        kids, note = [pupil(age, full, "both" if full else "part")], "pupil of 19 to 21 with a parent"
        if where < 0.12:
            adults, note = [dict(age=age, wages=0, extra={"is_in_secondary_school": True, "is_full_time_student": full})], "pupil of 19 to 21 who lives alone"
            kids = []
        elif where < 0.2:
            adults, note, relation, returns = [dict(age=R.randrange(19, 45), wages=adults[0]["wages"])], "pupil of 19 to 21 with a partner", "partner", 2
        elif where < 0.3:
            adults, note = [dict(age=45, wages=adults[0]["wages"], legal=False)], "pupil of 19 to 21, undocumented parent"
        elif where < 0.4:
            adults, returns, note = adults[:1], 2, "pupil of 19 to 21 with a parent, separate returns"
            if R.random() < 0.5:
                adults[0]["extra"] = {"own_children_in_household": 1}
                note += ", parent entered"
        if kids and R.random() < 0.3:
            kids[0].update(due=datetime.date(year, 1, 1) + DAY * R.randrange(0, 400), dated=R.random() < 0.5)
            note = "pregnant " + note
            unsure |= relation == "partner" and adults[0]["age"] - age >= 12
    elif draw < 0.95:
        due = datetime.date(year, 1, 1) + DAY * R.randrange(0, 500)
        style = R.choice(("only", "only", "only", "year", "year", "months", "january", "month each", "month each", "january month", "year month", "one month", "one month"))
        adults[0].update(age=R.randrange(19, 43), due=due, style=style)
        note = f"pregnant, no child, enters: {style}"
    elif draw < 0.98:
        adults[0].update(due=datetime.date(year, 1, 1) + DAY * R.randrange(0, 400), style="only")
        kids, note = small(1), "pregnant, with a child"
    else:
        note = "no child"
    cash = 0 if R.random() < 0.7 else R.randrange(100, 13001, 100)
    equity, kind, counted = 0, "", None
    if R.random() < 0.1:
        equity, kind = R.randrange(1000, 60001, 500), R.choice(("idle", "idle", "rented", "for sale", "out of reach"))
        if R.random() < 0.5:
            counted = equity if kind == "idle" else 0
        note += ", idle lot" if kind == "idle" else ", rented, for sale or out of reach"
        note += ", entry" if counted is not None else ", no entry"
        unsure |= counted is None
    return home("random", year, adults, kids, cash, equity, kind, counted, note, unsure, relation, returns)


def named():
    D = datetime.date
    P = lambda age=45, **k: dict(age=age, wages=0, **k)  # noqa: E731
    out = []

    def add(kind, adults, kids=(), year=2026, **k):
        out.append(home(kind, year, adults, list(kids), **k))

    add("parent, child of 8", [P(30)], [child(8)])
    add("parent, child of 8, $1,000 a month of wages", [dict(age=30, wages=12000)], [child(8)])
    add("couple, children of 8 and 10, $1,500 a month", [dict(age=35, wages=18000), P(35)], [child(8), child(10)])
    for full in (True, False):
        add(f"parent, pupil of 18, school entry alone, {'full' if full else 'part'} time", [P()], [pupil(18, full, "school")], unsure=not full)
    add("the same in 2025, full time", [P()], [pupil(18, True, "school")], year=2025)
    add("parent, pupil of 18, both entries", [P()], [pupil(18, True, "both")])
    add("parent, pupil of 18, false entered for full time", [P()], [pupil(18, False, "part")])
    add("parent, pupil of 18, and a child of 8", [P()], [pupil(18, True, "school"), child(8)])
    add("parent, 18 and not at school", [P()], [dict(age=18)])
    add("parent, pupil of 17, school entry alone", [P()], [pupil(17, True, "school")])
    for age in (19, 21, 22):
        add(f"parent, pupil of {age}, both entries", [P()], [pupil(age, True, "both")])
    add("parent, pupil of 19, school entry alone, full time", [P()], [pupil(19, True, "school")], unsure=True)
    add("parent, pupil of 21, part time", [P()], [pupil(21, False, "part")])
    add("pupil of 18 who lives alone", [dict(age=18, wages=0, extra={"is_in_secondary_school": True})])
    add("pregnant pupil of 18 alone, due April 1 entered", [dict(age=18, wages=0, extra={"is_in_secondary_school": True}, due=D(2026, 4, 1), style="year")])
    add("parent, pupil who turns 19 on July 1 by monthly ages, school entry alone", [P(extra={"monthly_age": {f"2026-{m:02d}": 45 for m in range(1, 13)}})],
        [{**pupil(18, True, "school"), "extra": {"monthly_age": {f"2026-{m:02d}": 18 if m < 7 else 19 for m in range(1, 13)}}}])
    W = 32
    add("pregnant, alone, only is_pregnant, due April 1", [P(W, due=D(2026, 4, 1))])
    for style in ("year", "months", "january"):
        add(f"pregnant, alone, due April 1, date entered: {style}", [P(W, due=D(2026, 4, 1), style=style)])
    for due in (D(2026, 1, 1), D(2025, 12, 31), D(2026, 4, 2), D(2026, 11, 30), D(2026, 12, 31), D(2027, 3, 1), D(2027, 3, 2)):
        add(f"pregnant, alone, due {due}, date entered for the year", [P(W, due=due, style="year")])
    add("pregnant, months 7, 8, 9 in January to March, then 0", [P(W, due=D(2026, 3, 15), style="given", months={"2026-01": 7, "2026-02": 8, "2026-03": 9, **{f"2026-{m:02d}": 0 for m in range(4, 13)}})])
    for m in (6, 7, 10, 11, 99):
        add(f"pregnant, month {m} entered for each month", [P(W, due=D(2026, 3, 15), style="given", months={f"2026-{x:02d}": m for x in range(1, 13)})], unsure=True)
    add("pregnant, month 8 for each month and a date 91 days after January 1", [P(W, due=D(2026, 4, 2), style="year", extra={"current_pregnancy_month": {f"2026-{x:02d}": 8 for x in range(1, 13)}})])
    for name, receipt in (("January 2 for January alone", {"2026-01": "2026-01-02"}), ("January 2 for the whole year", {"2026": "2026-01-02"}), ("January 31 for January alone", {"2026-01": "2026-01-31"}), ("February 1 for January alone", {"2026-01": "2026-02-01"})):
        add(f"pregnant, due April 2 for the year, receipt date {name}", [P(W, due=D(2026, 4, 2), style="year", receipt=receipt)])
    add("pregnant, due May 1 for the year, receipt date January 31 for January alone", [P(W, due=D(2026, 5, 1), style="year", receipt={"2026-01": "2026-01-31"})])
    add("pregnant, with a partner, due April 1 entered", [P(W, due=D(2026, 4, 1), style="year"), P(W)])
    add("pregnant, undocumented, due April 1 entered", [P(W, due=D(2026, 4, 1), style="year", legal=False)])
    for total, equity, cash in ((10000, 250, 9750), (10000.01, 250.01, 9750), (9999.99, 9999.99, 0), (10000, 10000, 0), (10000.01, 10000.01, 0)):
        add(f"parent, child, cash {cash} and idle lot {equity}", [P(30)], [child(8)], cash=cash, equity=equity, property_kind="idle")
    add("parent, child, $11,000 rented house", [P(30)], [child(8)], equity=11000, property_kind="rented", unsure=True)
    add("parent, child, $11,000 rented house, 0 entered as countable", [P(30)], [child(8)], equity=11000, property_kind="rented", counted=0)
    add("undocumented parent, citizen child of 8", [P(30, legal=False)], [child(8)])
    add("undocumented parent, citizen pupil of 20", [P(45, legal=False)], [pupil(20, True, "both")])
    # added with the repairs of this round
    for due, january in ((D(2026, 3, 15), 7), (D(2026, 7, 10), 3), (D(2026, 9, 5), 1), (D(2026, 1, 20), 9), (D(2026, 1, 3), 10)):
        add(f"pregnant, due {due}, month {january} entered for January alone", [P(W, due=due, style="given", months={"2026-01": january})])
        add(f"pregnant, due {due}, month {january} entered for the year", [P(W, due=due, style="given", months={"2026": january})])
    for due in (D(2026, 11, 12), D(2027, 2, 10)):
        add(f"pregnant, due {due}, date entered for January alone", [P(W, due=due, style="january")])
    add("pregnant, due January 20, month 8 entered for December 2025 alone", [P(W, due=D(2026, 1, 20), style="given", months={"2025-12": 8})])
    add("pregnant, due March 15, date entered for December 2025 alone", [P(W, due=D(2026, 3, 15), style="date given", dates=["2025-12"])])
    add("pregnant, due April 1, date entered for January and again for March", [P(W, due=D(2026, 4, 1), style="date given", dates=["2026-01", "2026-03"])])
    add("pregnant, due December 20, month 7 in October alone, and 9 in January from the pregnancy before", [P(W, due=D(2026, 12, 20), style="given", months={"2026-01": 9, "2026-10": 7})], unsure=True)
    add("pregnant, born early in month 8: 7, 8, then 0", [P(W, due=D(2026, 3, 15), style="given", months={"2026-01": 7, "2026-02": 8, **{f"2026-{m:02d}": 0 for m in range(3, 13)}})], unsure=True)
    add("pregnant, months 8, 9, 9 in January to March, then 0, due March 8", [P(W, due=D(2026, 3, 8), style="given", months={"2026-01": 8, "2026-02": 9, "2026-03": 9, **{f"2026-{m:02d}": 0 for m in range(4, 13)}})])
    add("pregnant, months 6, 6, 7, 8, 9, then 0, due May 30", [P(W, due=D(2026, 5, 30), style="given", months={"2026-02": 6, "2026-03": 6, "2026-04": 7, "2026-05": 8, **{f"2026-{m:02d}": 0 for m in range(6, 13)}})], unsure=True)
    add("pregnant, due April 1 for January alone, partner with $1,000 a month", [P(W, due=D(2026, 4, 1), style="january"), dict(age=32, wages=12000)])
    for kind in ("idle", "for sale", "out of reach"):
        add(f"parent, child, $11,000, {kind}, no entry", [P(30)], [child(8)], equity=11000, property_kind=kind, unsure=True)
        add(f"parent, child, $11,000, {kind}, entry", [P(30)], [child(8)], equity=11000, property_kind=kind, counted=11000 if kind == "idle" else 0)
    add("parent, child, $11,000 rented house, $250 a month of rent, no entry", [P(30, extra={"rental_income": 3000}, rent=3000)], [child(8)], equity=11000, property_kind="rented", unsure=True)
    add("parent, child, $11,000 rented house, $250 a month of rent, 0 entered", [P(30, extra={"rental_income": 3000}, rent=3000)], [child(8)], equity=11000, property_kind="rented", counted=0)
    add("parent, child, $30,000 idle lot, no entry", [P(30)], [child(8)], equity=30000, property_kind="idle", unsure=True)
    for lot, cash in ((9999.99, 0), (10000, 0), (10000.01, 0), (250, 9750), (250.01, 9750)):
        add(f"parent, child, cash {cash} and idle lot {lot}, entered as countable", [P(30)], [child(8)], cash=cash, equity=lot, property_kind="idle", counted=lot)
    for age in (19, 20, 21):
        add(f"pupil of {age} who lives alone, both entries", [dict(age=age, wages=0, extra={"is_in_secondary_school": True, "is_full_time_student": True})])
    add("pupil of 20 with a partner of 24, separate returns", [dict(age=24, wages=0)], [pupil(20, True, "both")], relation="partner", returns=2)
    add("pupil of 20 with a partner of 24, one return", [dict(age=24, wages=0)], [pupil(20, True, "both")], relation="partner", unsure=True)
    add("pupil of 20 beside somebody entered as unrelated", [P(45)], [{**pupil(20, True, "both"), "extra": {"is_related_to_head_or_spouse": False}}], relation="landlord")
    add("parent, pupil of 20, separate returns", [P(45)], [pupil(20, True, "both")], returns=2, unsure=True)
    add("parent entered as one, pupil of 20, separate returns", [P(45, extra={"own_children_in_household": 1})], [pupil(20, True, "both")], returns=2)
    add("grandparent of 70, pupil of 20", [P(70)], [pupil(20, True, "both")])
    add("two parents, pupil of 20", [P(45), P(47)], [pupil(20, True, "both")])
    add("parent, pupils of 20 and 17", [P(45)], [pupil(20, True, "both"), pupil(17, True, "both")])
    add("parent, undocumented pupil of 20", [P(45)], [{**pupil(20, True, "both"), "legal": False}])
    add("undocumented parent, citizen pupil of 20 and child of 8", [P(45, legal=False)], [pupil(20, True, "both"), child(8)])
    add("citizen parent, undocumented parent, citizen pupil of 20", [P(45), P(45, legal=False)], [pupil(20, True, "both")])
    # added with the repairs after the reading of 6ab09a40fd
    add("pregnant, due May 22, month 6 entered for February alone", [P(W, due=D(2026, 5, 22), style="given", months={"2026-02": 6})])
    add("pregnant, due June 7, a month entered for each month (6 and 6)", [P(W, due=D(2026, 6, 7), style="month each")])
    add("pregnant, due April 7, a month entered for each month (8 and 8)", [P(W, due=D(2026, 4, 7), style="month each")])
    add("pregnant, due March 8, a month entered for each month (9 and 9)", [P(W, due=D(2026, 3, 8), style="month each")])
    add("pregnant, due January 3, month 10 entered for the year", [P(W, due=D(2026, 1, 3), style="given", months={"2026": 10})])
    add("pregnant, due March 15, month 7 entered for 2025 and for 2026", [P(W, due=D(2026, 3, 15), style="given", months={"2025": 7, "2026": 7})])
    add("pregnant, due May 22, month 6 for February and again for March alone", [P(W, due=D(2026, 5, 22), style="given", months={"2026-02": 6, "2026-03": 6})], unsure=True)
    C = {"own_children_in_household": 1}
    for dated in (True, False):
        q = {**pupil(20, True, "both"), "due": D(2026, 4, 1), "dated": dated}
        t = "due April 1 entered" if dated else "due April 1, no entry"
        add(f"parent, pregnant pupil of 20 with a separate return, {t}", [P(45)], [q], returns=2, unsure=True)
        add(f"parent, pregnant pupil of 20, one return, {t}", [P(45)], [q])
        add(f"parent, pregnant pupil of 20, one return, school entry alone, {t}", [P(45)], [{**q, "says": "school"}])
        add(f"parent entered as one, pregnant pupil of 20 with a separate return, {t}", [P(45, extra=C)], [q], returns=2)
        add(f"partner of 24, pregnant pupil of 20, separate returns, {t}", [P(24)], [q], relation="partner", returns=2)
        add(f"partner of 31, pregnant pupil of 20, separate returns, {t}", [P(31)], [q], relation="partner", returns=2)
        add(f"partner of 32, pregnant pupil of 20, separate returns, {t}", [P(32)], [q], relation="partner", returns=2, unsure=True)
        add(f"landlord of 45, pregnant pupil of 20 entered as unrelated, {t}", [P(45)], [{**q, "extra": {"is_related_to_head_or_spouse": False}}], relation="landlord")
        add(f"undocumented parent, pregnant citizen pupil of 20, {t}", [P(45, legal=False)], [q])
        for who in ("parent", "grandparent"):
            up = P(45 if who == "parent" else 70, extra={"is_tax_unit_dependent": True, f"is_{who}_of_filer_or_spouse": True})
            add(f"pregnant pupil of 20 who claims a {who}, {t}", [up], [{**q, "extra": {"is_tax_unit_dependent": False}}])
    add("pupil of 20 who claims a parent", [P(45, extra={"is_tax_unit_dependent": True, "is_parent_of_filer_or_spouse": True})], [{**pupil(20, True, "both"), "extra": {"is_tax_unit_dependent": False}}])
    add("landlord of 45 with a child of their own, pupil of 20 entered as unrelated", [P(45, extra=C)], [{**pupil(20, True, "both"), "extra": {"is_related_to_head_or_spouse": False}}], relation="landlord")
    grown, both = dict(age=25), pupil(20, True, "both")
    add("partner of 48 with a grown child, pupil of 20, separate returns", [P(48, extra=C)], [both, grown], relation="partner", returns=2)
    add("the same with parent ids", [P(48, extra={**C, "person_id": 1})], [{**both, "extra": {"person_id": 2}}, {**grown, "extra": {"person_id": 3, "parent_1_id": 1}}], relation="partner", returns=2)
    add("parent of 48 of a grown child and a pupil of 20, separate returns", [P(48, extra={"own_children_in_household": 2})], [both, grown], returns=2)
    add("undocumented parent who claims a citizen pupil of 20, unrelated citizen", [P(45, legal=False), P(45)], [both], groups=[["adult0", "kid0"], ["adult1"]], single=True)
    out[-1]["law"] = out[-1]["manual"] = 9 * 260 + 3 * 267  # the citizen is no relative and not in the unit, so the pupil is paid alone
    add("parent of 45 with a parent id, pupil of 20, separate returns", [P(45, extra={"person_id": 1})], [{**both, "extra": {"person_id": 2, "parent_1_id": 1}}], returns=2)
    for gap in (11, 12):
        add(f"parent entered as one and {gap} years older, pupil of 20, separate returns", [P(20 + gap, extra=C)], [both], returns=2, unsure=True)
    return out


def neighbours(year):
    D = datetime.date
    each = lambda v: {f"{year}-{m:02d}": v for m in range(1, 13)}  # noqa: E731
    return [
        home("couple with two children", year, [dict(age=35, wages=24000), dict(age=34, wages=0)], [child(4), child(9)]),
        home("parent and pupil of 20", year, [dict(age=45, wages=0)], [pupil(20, True, "both")]),
        home("pregnant, dates by month", year, [dict(age=30, wages=0, due=D(year, 9, 5), style="months", receipt={f"{year}-01": f"{year}-01-15"})], []),
        home("pregnant, months by month", year, [dict(age=30, wages=0, due=D(year, 9, 5), style="given", months=each(3))], []),
        home("pregnant, month 7 for the year", year, [dict(age=30, wages=0, due=D(year, 3, 15), style="given", months={str(year): 7})], []),
        home("pregnant, month 7 for January alone", year, [dict(age=30, wages=0, due=D(year, 3, 15), style="given", months={f"{year}-01": 7})], []),
        home("pregnant, month 7 for March alone", year, [dict(age=30, wages=0, due=D(year, 5, 15), style="given", months={f"{year}-03": 7})], []),
    ]


def all_homes():
    R.seed(11581202612281522)
    homes = [random_home(year) for year in (2026, 2025) for _ in range(500)]
    homes += named()
    for i, h in enumerate(homes):
        h["id"] = i
    return homes
