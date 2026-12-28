"""1,500 made-up New Jersey homes with a pupil or student, every third with a parent on SSI, and the lawful WFNJ/TANF grant of each month worked out
from the state's rule (N.J.A.C. 10:90-2.7, 2.8, 3.3, 3.8, 3.12, 3.16(b), 3.19) without the model. The law uses each person's true school; the entries are true too, or left out."""
import random

PAY = {201501: (162, 322, 424, 488, 552, 616, 677, 728, 50), 201807: (178, 354, 466, 537, 607, 678, 745, 801, 55), 201907: (214, 425, 559, 644, 728, 814, 894, 961, 66)}
LIMIT = (321, 638, 839, 966, 1092, 1221, 1341, 1442, 99)


def homes(n=1500, seed=1341127):
    r, out = random.Random(seed), []
    for i in range(n):
        ssi = i % 3 == 0
        couple = r.random() < 0.25
        kids = []
        for k in range(r.choices((1, 2, 3, 4), (30, 38, 22, 10))[0]):
            age = r.choices((14, 15, 16, 17, 18), (12, 13, 20, 25, 30))[0] if k == 0 else r.randint(1, 18)
            # full: full-time school, part: part-time school, left: out of school
            school = "none" if age < 5 else "full" if age < 16 else r.choices(("full", "part", "left"), (62, 30, 8) if age < 18 else (50, 50, 0))[0]
            pay = r.randint(1, 45) * 20 if age >= 14 and r.random() < 0.4 else 0
            kids.append(dict(age=age, school=school, pay=pay, hours=r.randint(2, 30) if pay else 0, support=r.choice((60, 100, 150, 200, 300)) if r.random() < 0.12 else 0))
        age = r.randint(38, 58)
        parents = [dict(age=age + (r.randint(-8, 8) if k else 0), pay=0, hours=0, pension=0, paid=0, ssi=False) for k in range(2 if couple else 1)]
        first = parents[0]
        if ssi:
            first["ssi"] = True
            first["pension"] = r.choice((0, 40, 50, 100, 150, 200, 250, 300))
        elif r.random() < 0.5:
            first["pension"] = r.randint(0, 20) * 20
        else:
            first["pay"], first["hours"] = r.randint(5, 45) * 20, r.randint(8, 40)
        if r.random() < 0.25:
            first["paid"] = r.randint(2, 15) * 10
        if couple and r.random() < 0.4:
            parents[1]["pay"], parents[1]["hours"] = r.randint(5, 40) * 20, r.randint(8, 40)
        out.append(dict(parents=parents, kids=kids, count=r.random() < 0.6, entries=i % 10 < 8, ssi=ssi,
                        part18=any(k["age"] == 18 and k["school"] == "part" for k in kids)))
    return out


def table(year, m):
    return PAY[max(k for k in PAY if k <= year * 100 + m)]


def level(t, n):
    return t[min(n, 8) - 1] + t[8] * max(n - 8, 0)


def law(h, year):
    got = []
    children = [k for k in h["kids"] if k["age"] < 18 or k["school"] == "full"]
    members = [p for p in h["parents"] if not p["ssi"]]
    outside = [p for p in h["parents"] if p["ssi"]]
    n = len(children) + len(members)
    for m in range(1, 13):
        if not children:
            got.append(0)
            continue
        p = level(table(year, m), n)
        limit = level(LIMIT, n) if year * 100 + m >= 201907 else round(1.5 * p + 1e-9)
        rate = lambda x: 1 if m == 1 else 0.75 if m < 8 and x["hours"] >= 20 else 0.5
        support = sum(k["support"] for k in children)
        exempt = lambda k: k["school"] == "full"  # pay starts at 14, in middle or secondary school
        sums = []
        for net in (False, True):
            left = lambda x: x["pay"] * ((1 - rate(x)) if net else 1)
            mine = sum(left(x) + x["pension"] for x in members) + sum(left(k) for k in children if not exempt(k))
            mine += max(support - (100 if len(children) == 1 else 200), 0) if net else support
            # 3.12(a): a parent's income is there for children under 18, a spouse's for the other spouse.
            deemed = max(sum(left(x) + x["pension"] - x["paid"] for x in outside), 0) if members or any(k["age"] < 18 for k in children) else 0
            sums.append(max(mine + deemed - sum(x["paid"] for x in members), 0))
        got.append(max(p - sums[1], 0) if sums[0] <= limit and sums[1] < p else 0)
    return got


def situation(hs, year, entries):
    """The homes with every school entry, or those with is_in_secondary_school only, in a run of their own: an entry for one person fills in everybody else's."""
    people, marital, units = {}, {}, {}
    for j, h in hs:
        ids = []
        for k, p in enumerate(h["parents"]):
            row = {"age": p["age"], "pension_income": p["pension"] * 12, "employment_income_before_lsr": p["pay"] * 12, "weekly_hours_worked_before_lsr": p["hours"], "child_support_expense": p["paid"] * 12, "receives_ssi": p["ssi"]}
            if h["count"]:
                row["own_children_in_household"] = len(h["kids"])
            if entries:
                row |= {"is_full_time_student": False, "is_in_k12_school": False}
            people[f"p{j}_{k}"] = row
            ids.append(f"p{j}_{k}")
        marital[f"m{j}"] = {"members": list(ids)}
        for k, c in enumerate(h["kids"]):
            row = {"age": c["age"], "employment_income_before_lsr": c["pay"] * 12, "weekly_hours_worked_before_lsr": c["hours"], "child_support_received": c["support"] * 12, "is_tax_unit_dependent": True,
                   "is_in_secondary_school": c["age"] >= 14 and c["school"] in ("full", "part")}
            if entries:
                row |= {"is_full_time_student": c["school"] == "full", "is_in_k12_school": c["school"] in ("full", "part")}
            people[f"c{j}_{k}"] = row
            ids.append(f"c{j}_{k}")
            marital[f"n{j}_{k}"] = {"members": [f"c{j}_{k}"]}
        units[f"u{j}"] = {"members": ids}
    return {"people": {p: {v: {str(year): x} for v, x in row.items()} for p, row in people.items()}, "marital_units": marital, "tax_units": units, "spm_units": units,
            "households": {u: {"members": x["members"], "state_code": {str(year): "NJ"}} for u, x in units.items()}}


PT = dict(age=18, is_in_secondary_school=True, is_full_time_student=False, is_tax_unit_dependent=True)
FT = dict(is_in_secondary_school=True, is_full_time_student=True, is_tax_unit_dependent=True)
WORK = dict(employment_income_before_lsr=9_600, weekly_hours_worked_before_lsr=10)
S2 = dict(age=44, receives_ssi=True, own_children_in_household=2)
C9 = dict(age=9, is_full_time_student=True)
# name: (year, people, by law)
EXAMPLES = {
    "parent on SSI, $150 pension, child of 9, part-time student of 18": (2026, [S2 | dict(taxable_private_pension_income=1_800), PT, C9], 768),
    "same in 2018": (2018, [S2 | dict(taxable_private_pension_income=1_800), PT, C9], 240),
    "same, no own-child count": (2026, [dict(age=44, receives_ssi=True, taxable_private_pension_income=1_800), PT, C9], 768),
    "same, student full-time": (2026, [S2 | dict(taxable_private_pension_income=1_800), dict(age=18) | FT, C9], 3300),
    "parent on SSI, $100, part-time student is the only child": (2026, [dict(age=44, receives_ssi=True, own_children_in_household=1, pension_income=1_200), PT], 0),
    "pupil of 16 with $800, part-time student of 18, 2018": (2018, [dict(age=43, own_children_in_household=2, is_full_time_student=False), PT, dict(age=16) | FT | WORK], 4056),
    "same, 2026": (2026, [dict(age=43, own_children_in_household=2, is_full_time_student=False), PT, dict(age=16) | FT | WORK], 5100),
    "same, 2026, no own-child count": (2026, [dict(age=43), PT, dict(age=16) | FT | WORK], 5100),
    "one cent of yearly pay, parent on SSI with $50": (2026, [S2 | dict(taxable_private_pension_income=600, is_in_k12_school=False), dict(age=16, employment_income_before_lsr=0.01), dict(age=8)], 4500),
    "pension $163 and support paid $111, only child a part-time student of 18": (2026, [dict(age=43, own_children_in_household=1, pension_income=1_956, child_support_expense=1_332), PT], 0),
    "same, no own-child count": (2026, [dict(age=43, pension_income=1_956, child_support_expense=1_332), PT], 0),
    "pension $296, support paid $112, child of 8, part-time student": (2026, [dict(age=43, own_children_in_household=2, pension_income=3_552, child_support_expense=1_344), PT, dict(age=8, is_full_time_student=True)], 2892),
    "same, no own-child count": (2026, [dict(age=43, pension_income=3_552, child_support_expense=1_344), PT, dict(age=8, is_full_time_student=True)], 2892),
    "child of 9 with $200 of support, part-time student": (2026, [dict(age=43, own_children_in_household=2), PT, C9 | dict(child_support_received=2_400)], 3900),
    "same, no own-child count": (2026, [dict(age=43), PT, C9 | dict(child_support_received=2_400)], 3900),
    "part-time student with a child of their own": (2026, [dict(age=44, pension_income=3_600, child_support_expense=1_440), PT | dict(own_children_in_household=1), dict(age=1)], 5100),
    "can't separate: parent on SSI with $200, false on school for the parent, child of 16 with $180 at 2 hours, no school entry (left school 1,710, full-time 2,700)": (2026, [S2 | dict(taxable_private_pension_income=2_400, is_in_k12_school=False), dict(age=16, employment_income_before_lsr=2_160, weekly_hours_worked_before_lsr=2), dict(age=8)], 1710),
    "same, own false on is_in_k12_school": (2026, [S2 | dict(taxable_private_pension_income=2_400), dict(age=16, employment_income_before_lsr=2_160, weekly_hours_worked_before_lsr=2, is_in_k12_school=False), dict(age=8)], 1710),
    "same, own true on is_in_secondary_school": (2026, [S2 | dict(taxable_private_pension_income=2_400), dict(age=16, employment_income_before_lsr=2_160, weekly_hours_worked_before_lsr=2, is_in_secondary_school=True), dict(age=8)], 2700),
    "must not move: $600 of pay at 30 hours, child of 8": (2026, [dict(age=40, employment_income_before_lsr=7_200, weekly_hours_worked_before_lsr=30), dict(age=8)], 2700),
    "must not move: parent on SSI with $100, child of 8": (2026, [dict(age=45, receives_ssi=True, social_security=1_200, own_children_in_household=1), dict(age=8)], 1368),
}


def example(name):
    year, rows, _ = EXAMPLES[name]
    ids = [f"x{k}" for k in range(len(rows))]
    one = {"u": {"members": ids}}
    return year, {"people": {p: {v: {str(year): x} for v, x in row.items()} for p, row in zip(ids, rows)}, "marital_units": {p: {"members": [p]} for p in ids}, "tax_units": one, "spm_units": one,
                  "households": {"u": {"members": ids, "state_code": {str(year): "NJ"}}}}
