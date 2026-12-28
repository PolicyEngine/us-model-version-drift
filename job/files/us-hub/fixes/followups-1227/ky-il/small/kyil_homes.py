"""Made-up homes for Kentucky child care, Illinois child care and Illinois family planning, with the lawful amount of each.

The lawful amounts are worked out here from the rules. Nothing here reads the model.
Kentucky: 922 KAR 2:160 Sections 3(1)(b), 10 and 11, DCC-300 (Licensed Type I, two counties), DCC-113 income limits.
Illinois child care: IDHS 04.02.01, 23 Ill. Adm. Code 2060.310 and the copayment charts for families of two and three.
Illinois family planning: 42 CFR 435.603(k), IRS Notice 2014-7, the 2025 and 2026 guidelines for two people.
"""

import random

R = random.Random(202612280340)
NEW = ("ky_ccap_child_can_care_for_self", "il_ccap_works_in_child_care")


def pick(*options):
    return R.choice(options)


def home(program, kind, year, state, people, returns, couples, bill=None, county=None):
    alone = [[p] for p in people if p not in sum(couples, [])]
    return dict(program=program, kind=kind, year=year, state=state, county=county, people=people,
                tax=returns, marital=couples + alone, bill=bill)


# --- Kentucky child care ------------------------------------------------------------------------------------------
# DCC-300, Licensed Type I: (full day, part day) under 3, 3 to 5, and from 6.
RATES = {"JEFFERSON_COUNTY_KY": [(47, 43), (41, 34), (37, 32)], "ALLEN_COUNTY_KY": [(29, 27), (28, 26), (27, 24)]}
# DCC-113 and Volume 8, MS 2505: monthly income limit by family size, through September and from October 2026.
LIMIT = {2: (4862, 5016), 3: (6005, 6196), 4: (7149, 7376), 5: (8293, 8556), 6: (9437, 9736)}


def ky_fee(income, size):
    """Section 11(3)(a): $4 a day from $1,600 a month for two people, $1 more for each $300, $1 less for each further member."""
    fee = 0 if income < 1600 else 4 + int((income - 1600) // 300)
    return min(max(fee - (size - 2), 0), 25)


def ky_law(wages, size, kids, county):
    """kids: dicts with age, special, incapable, court, days, price (a day), part."""
    income, total = wages / 12, 0
    for month in range(1, 13):
        if income > LIMIT[size][month >= 10]:
            continue
        paid, days = 0, 0
        for k in kids:
            teen = k["incapable"] or k["court"]
            if not (k["age"] < 13 or (k["age"] < 19 and teen)) or not k["days"]:
                continue
            rate = RATES[county][0 if k["age"] < 3 else 1 if k["age"] < 6 else 2][k["part"]]
            if k["special"] or (13 <= k["age"] < 19 and teen):
                rate += 5
            paid += min(rate, k["price"]) * k["days"]
            days = max(days, k["days"])
        total += max(paid - ky_fee(income, size) * days, 0)
    return total


def ky_home(kind, wages, adults, kids, county="JEFFERSON_COUNTY_KY", own_charges=False):
    people, names = {}, []
    for n in range(adults):
        people[f"parent{n}"] = dict(age=35 + n, employment_income=wages / adults, weekly_hours_worked_before_lsr=30)
        names.append(f"parent{n}")
    bill = 0
    for n, k in enumerate(kids):
        for key, value in dict(special=False, incapable=False, court=False, days=0, price=0, part=False, entries=()).items():
            k.setdefault(key, value)
        p = dict(age=k["age"])
        if k["age"] >= 19:
            p["is_full_time_student"] = True
        if k["special"]:
            p["is_disabled"] = True
        if k["court"]:
            p["is_under_court_supervision"] = True
        p.update({name: True for name in k["entries"]})
        charge = k["price"] * k["days"] * 12
        bill += charge
        if k["days"]:
            p["childcare_attending_days_per_month"] = k["days"]
            if k["part"]:
                p["childcare_hours_per_day"] = 4
        if own_charges:
            p["pre_subsidy_childcare_expenses"] = charge
        people[f"child{n}"] = p
    returns = [list(people)]
    h = home("KY child care", kind, 2026, "KY", people, returns, [names] if adults == 2 else [], None if own_charges else bill, county)
    h["law"] = {"ky_ccap": ky_law(wages, len(people), kids, county)}
    prices = {k["price"] for k in kids if k["days"]}
    days = {k["days"] for k in kids if k["days"]}
    h["note"] = f"{'own charges' if own_charges else 'one bill'}, {'equal' if len(prices) < 2 and len(days) < 2 else 'unequal'} care"
    return h


INCAPABLE, CAPABLE = "is_incapable_of_self_care", "ky_ccap_child_can_care_for_self"


def ky_random():
    teen_first, kids = R.random() < 0.75, []
    same = R.random() < 0.5
    price, days = R.randint(12, 60), pick(20, 20, 20, 15, 10)
    for n in range(pick(1, 1, 2, 2, 2, 3, 3, 4)):
        k = dict(age=R.randint(12, 19) if n == 0 and teen_first else R.randint(1, 14))
        k["special"] = R.random() < (0.55 if k["age"] >= 13 else 0.1)
        k["incapable"] = R.random() < (0.5 if k["special"] else 0.25 if k["age"] >= 13 else 0.03)
        k["court"] = k["age"] >= 12 and R.random() < 0.05
        if R.random() < (0.9 if n == 0 else 0.55):
            k["days"] = days if same else pick(20, 20, 15, 10, 5, 2)
            k["price"] = price if same else R.randint(12, 60)
            k["part"] = R.random() < 0.25
        entries = []
        if k["incapable"] and R.random() < (0.7 if k["special"] else 0.9):
            entries.append(INCAPABLE)
        if k["special"] and not k["incapable"] and k["age"] >= 13 and R.random() < 0.7:
            entries.append(CAPABLE)
        k["entries"] = entries
        kids.append(k)
    wages = pick(9_600, 12_000, 18_000, 24_000, 30_000, 36_000, 48_000, 60_000, 90_000)
    return ky_home("random", wages, pick(1, 1, 1, 2), kids, pick(*RATES), R.random() < 0.25)


# --- Illinois child care ------------------------------------------------------------------------------------------
# Lowest monthly income of each row and its copayment, families of two and three: July 2025 chart, July 2026 chart.
CHART = {
    2: ([(0, 1), (1764, 18), (1940, 39), (2116, 63), (2292, 92), (2469, 123), (2645, 159), (2821, 197), (2997, 210), (3174, 222), (3350, 235), (3526, 247), (3702, 259)],
        [(0, 1), (1804, 18), (1985, 40), (2165, 65), (2345, 94), (2526, 126), (2706, 162), (2886, 202), (3067, 215), (3247, 227), (3427, 240), (3608, 253), (3788, 265)]),
    3: ([(0, 1), (2222, 22), (2444, 49), (2666, 80), (2888, 116), (3110, 156), (3332, 200), (3554, 249), (3776, 264), (3999, 280), (4221, 295), (4443, 311), (4665, 327)],
        [(0, 1), (2278, 23), (2505, 50), (2733, 82), (2961, 118), (3188, 159), (3416, 205), (3644, 255), (3871, 271), (4099, 287), (4327, 303), (4554, 319), (4782, 335)]),
}


def il_copay(income, size, month, half, worker):
    row = [amount for start, amount in CHART[size][month >= 7] if income >= start][-1]
    amount = row / 2 if half and (month >= 9 or month <= 5) else row
    return min(amount, 1) if worker else amount


def il_home(kind, wages, kids, second=False, worker=False, entry=(), start=1, months=None, extra=None, cents=None):
    """kids: dicts with age, part, charge (a month). worker: a parent works in child care from month `start` on. entry: who has the yes."""
    people = {"parent0": dict(age=33, employment_income=wages / (2 if second else 1))}
    couples = []
    if second:
        people["parent1"] = dict(age=31, employment_income=wages / 2)
        couples = [["parent0", "parent1"]]
    for n, k in enumerate(kids):
        p = dict(age=k["age"], childcare_attending_days_per_month=20, childcare_hours_per_day=4 if k["part"] else 9)
        if k["age"] >= 5:
            p["is_in_k12_school"] = True
        if months:
            p["monthly_age"] = months
        people[f"child{n}"] = p
    returns, grown = [list(people)], 0
    if extra:
        people["other"] = dict(age=extra["age"], employment_income=extra["wages"], **extra.get("more", {}))
        grown = extra["wages"]
        (returns.append(["other"]) if extra["own_return"] else returns[0].append("other"))
    for who in entry:
        people[who]["il_ccap_works_in_child_care"] = {f"2026-{m:02d}": m >= start for m in range(1, 13)} if start > 1 else True
    charge = sum(k["charge"] for k in kids)
    h = home("IL child care", kind, 2026, "IL", people, returns, couples, charge * 12, "COOK_COUNTY_IL")
    income, size = (wages + grown) / 12, len(people)
    half = all(k["part"] and k["age"] >= 5 for k in kids)
    halves = {m: half for m in range(1, 13)}
    if months:  # 5 or older in September of that school year
        halves = {m: False for m in range(1, 13)}
    due = [il_copay(income, size, m, halves[m], worker and m >= start) for m in range(1, 13)]
    h["law"] = {"il_ccap_copay": sum(due), "il_ccap": sum(max(charge - d, 0) for d in due)}
    h["note"] = "a yes for " + ", ".join(entry) if entry else "no yes"
    return h


def il_random():
    kids = [dict(age=pick(1, 2, 3, 4, 6, 7, 8, 9, 10, 11), part=R.random() < 0.55, charge=R.randint(150, 440))]
    form = R.random()
    second = form < 0.25
    if form > 0.75:
        kids.append(dict(age=pick(1, 3, 6, 8, 10, 12), part=R.random() < 0.6, charge=kids[0]["charge"]))
    extra = None
    if not second and len(kids) == 1 and R.random() < 0.25:
        on = R.random() < 0.6
        extra = dict(age=pick(19, 20, 21) if on else R.randint(22, 60), wages=R.randrange(3_000, 15_000), own_return=not on, more=dict(is_full_time_student=True) if on else {})
    size = 1 + second + len(kids) + bool(extra)
    top = {2: 3_900, 3: 4_900}[size] * 12 - (extra or {}).get("wages", 0)
    wages = pick(R.randrange(6_000, top), R.randrange(18_000, top), R.randrange(int(top * 0.6), top))
    worker = R.random() < 0.5
    entry = [pick("parent0", "parent1") if second else "parent0"] if worker and R.random() < 0.85 else []
    if extra and not extra["own_return"] and R.random() < 0.6:
        entry.append("other")
    start = pick(1, 1, 1, 1, 4, 9) if worker else 1
    return il_home("random", wages, kids, second, worker, entry, start, extra=extra)


# --- Illinois family planning -------------------------------------------------------------------------------------
GUIDELINE = {2025: 21_150, 2026: 21_640}


def fpp_home(kind, year, adults, dependents=(), couple=False, entered=None):
    """adults, dependents: dicts with wages (the pay included), pay, interest, benefits, pretax. entered: None, "agi" or "magi"."""
    people, law, names = {}, [], []
    for n, a in enumerate([*adults, *dependents]):
        for key in ("wages", "pay", "interest", "benefits", "pretax"):
            a.setdefault(key, 0)
        name = f"adult{n}" if n < len(adults) else f"dependent{n}"
        p = dict(age=a.get("age", 40 + n))
        for var, key in (("employment_income", "wages"), ("qualified_medicaid_waiver_payments", "pay"), ("tax_exempt_interest_income", "interest"),
                         ("social_security_disability", "benefits"), ("traditional_401k_contributions", "pretax")):
            if a[key]:
                p[var] = a[key]
        taxable_wages = a["wages"] - a["pretax"]
        agi = taxable_wages - min(a["pay"], taxable_wages)
        magi = agi + a["interest"] + a["benefits"]
        if entered == "agi" and n < len(adults):
            p["adjusted_gross_income_person"] = agi
        if entered == "magi" and n < len(adults):
            p["medicaid_magi_person"] = magi
        people[name] = p
        names.append(name)
        law.append(a.get("law", magi) / GUIDELINE[year])
    h = home("IL family planning", kind, year, "IL", people, [names], [names[:2]] if couple else [], None, "COOK_COUNTY_IL")
    h["law"] = {"il_fpp_income_level": law, "il_fpp_income_eligible": [x <= 2.13 for x in law]}
    h["note"] = {None: "wages", "agi": "adjusted gross income entered", "magi": "Medicaid income entered"}[entered]
    return h


def fpp_random():
    def adult(age):
        wages = pick(R.randrange(8_000, 80_000, 100), R.randrange(38_000, 60_000, 50))
        a = dict(age=age, wages=wages, pay=pick(0, 0, R.randrange(500, 20_000, 50), wages))
        if R.random() < 0.2:
            a["interest"] = R.randrange(100, 5_000, 50)
        if R.random() < 0.12:
            a["pretax"] = R.randrange(500, 8_000, 100)
        return a
    couple, entered = R.random() < 0.35, pick(None, None, None, "agi", "magi")
    adults = [adult(R.randint(20, 60)) for _ in range(1 + couple)]
    if entered is None and R.random() < 0.2:
        adults[0]["benefits"] = R.randrange(2_000, 24_000, 100)
    dependents = []
    if R.random() < 0.15 and entered is None and adults[0]["age"] >= 40:
        wages = R.randrange(2_000, 14_000, 100)
        dependents = [dict(age=R.randint(17, 18), wages=wages, pay=pick(0, wages // 2, wages))]
    return fpp_home("random", pick(2025, 2026, 2026), adults, dependents, couple, entered)


# --- Homes with a name -------------------------------------------------------------------------------------------
def named():
    out = []
    add = lambda text, h: out.append({**h, "kind": text})
    care = dict(days=20, price=20)
    y8, y6 = (lambda **k: dict(age=8, **k)), (lambda **k: dict(age=6, **k))
    ky = lambda text, kids, wages=12_000, adults=1, **k: add(text, ky_home("", wages, adults, kids, **k))
    for age in (12, 13, 15, 17, 18):
        ky(f"disabled {age}, can care for self, entry yes; child of 8 at home; $4,800", [dict(age=age, special=True, entries=[CAPABLE], **care), y8()])
    for age in (13, 15, 18):
        ky(f"disabled {age}, can care for self, no entry; child of 8 at home; $4,800", [dict(age=age, special=True, **care), y8()])
        ky(f"disabled {age}, can't care for self, no entry; child of 8 at home; $4,800", [dict(age=age, special=True, incapable=True, **care), y8()])
    for age in (12, 13, 15, 18, 19):
        ky(f"{age}, can't care for self, entry yes, not disabled; child of 8 at home; $4,800", [dict(age=age, incapable=True, entries=[INCAPABLE], **care), y8()])
        ky(f"{age}, can't care for self, entry yes, not disabled; child of 8 at home; $12,000", [dict(age=age, incapable=True, entries=[INCAPABLE], days=20, price=50), y8()])
    ky("disabled 15 under court supervision, can care for self, entry yes; $4,800", [dict(age=15, special=True, court=True, entries=[CAPABLE], **care), y8()])
    ky("disabled 15, can't care for self, both entries yes; $4,800", [dict(age=15, special=True, incapable=True, entries=[CAPABLE, INCAPABLE], **care), y8()])
    few = dict(days=2, price=20)
    ky("disabled 15, can care for self, entry yes, 2 days a month; child of 8 in care at $18; child of 6 at home; one bill", [dict(age=15, special=True, entries=[CAPABLE], **few), y8(days=20, price=18), y6()])
    ky("the same, each child's own charge", [dict(age=15, special=True, entries=[CAPABLE], **few), y8(days=20, price=18), y6()], own_charges=True)
    ky("disabled 18, can care for self, entry yes; child of 8 in care too; one bill of $9,600", [dict(age=18, special=True, entries=[CAPABLE], **care), y8(**care)])
    ky("the same, each child's own charge", [dict(age=18, special=True, entries=[CAPABLE], **care), y8(**care)], own_charges=True)
    ky("disabled 15, can care for self, entry yes; child of 8 in care too; one bill of $9,600", [dict(age=15, special=True, entries=[CAPABLE], **care), y8(**care)])
    ky("15, can't care for self, entry yes; child of 8 in care too; child of 6 at home; one bill of $9,600", [dict(age=15, incapable=True, entries=[INCAPABLE], **care), y8(**care), y6()])
    ky("15, can't care for self, entry yes, $10 a day; child of 8 in care at $60; one bill", [dict(age=15, incapable=True, entries=[INCAPABLE], days=20, price=10), y8(days=20, price=60)])
    ky("the same, each child's own charge", [dict(age=15, incapable=True, entries=[INCAPABLE], days=20, price=10), y8(days=20, price=60)], own_charges=True)
    ky("child of 8 in care, child of 6 at home; $4,800, wages $36,000", [y8(**care), y6()], 36_000)
    ky("children of 4 and 8 in care, two parents; $9,600, wages $30,000", [dict(age=4, **care), y8(**care)], 30_000, 2)

    il = lambda text, *a, **k: add(text, il_home("", *a, **k))
    four, seven = [dict(age=4, part=False, charge=400)], [dict(age=7, part=True, charge=300)]
    il("parent works in child care, entry yes; child of 4; $28,800", 28_800, four, worker=True, entry=["parent0"])
    il("parent works in child care, no entry; child of 4; $28,800", 28_800, four, worker=True)
    il("parent with another job; child of 4; $28,800", 28_800, four)
    il("parent works in child care from July, entry yes from July; child of 4; $28,800", 28_800, four, worker=True, entry=["parent0"], start=7)
    il("second parent works in child care, entry yes; child of 7, part days; $36,000", 36_000, seven, second=True, worker=True, entry=["parent1"])
    ages = {"2026-09": 4.95, "2026-10": 5.03}
    il("parent works in child care, entry yes; child 4.95 in September and 5.03 in October; $28,800", 28_800, [dict(age=5, part=True, charge=400)], worker=True, entry=["parent0"], months=ages)
    il("parent works in child care, entry yes; child of 7, part days; $14,400", 14_400, seven, worker=True, entry=["parent0"])
    grown = dict(age=20, wages=9_600, own_return=False)
    il("student of 20 on the parent's return works in child care, entry yes for the student; child of 4; $28,800 and $9,600", 28_800, four, entry=["other"], extra=dict(grown, more=dict(is_full_time_student=True)))
    il("child of 20, no student, no role entered, works in child care, entry yes for that child; child of 4; $28,800 and $9,600", 28_800, four, entry=["other"], extra=grown)
    il("the same child of 20, entered as a dependent", 28_800, four, entry=["other"], extra=dict(grown, more=dict(is_tax_unit_dependent=True)))
    il("aunt with her own return works in child care, entry yes for her; child of 4; $28,800 and $9,600", 28_800, four, entry=["other"], extra=dict(age=30, wages=9_600, own_return=True))
    il("the same aunt, no entry", 28_800, four, extra=dict(age=30, wages=9_600, own_return=True))

    fp = lambda text, *a, **k: add(text, fpp_home("", 2026, *a, **k))
    fp("caregiver, $50,000 of wages, $10,000 of them the pay", [dict(wages=50_000, pay=10_000)])
    fp("no such pay, $50,000 of wages", [dict(wages=50_000)])
    fp("caregiver with $2,000 of exempt interest", [dict(wages=50_000, pay=10_000, interest=2_000)])
    fp("caregiver with $3,907 of the pay", [dict(wages=50_000, pay=3_907)])
    fp("caregiver with $3,906 of the pay", [dict(wages=50_000, pay=3_906)])
    fp("caregiver, $12,000 of Social Security and $40,000 of wages, $10,000 of them the pay", [dict(wages=40_000, pay=10_000, benefits=12_000)])
    fp("caregiver, adjusted gross income of $40,000 entered", [dict(wages=50_000, pay=10_000)], entered="agi")
    fp("caregiver, Medicaid income of $40,000 entered", [dict(wages=50_000, pay=10_000)], entered="magi")
    fp("couple, only the second has the pay", [dict(wages=50_000), dict(wages=50_000, pay=10_000)], couple=True)
    fp("parent and a dependent of 18 whose wages are all the pay", [dict(wages=40_000)], [dict(age=18, wages=9_000, pay=9_000)])
    fp("caregiver who left the $10,000 of pay out of the wages, $50,000 entered", [dict(wages=50_000, pay=10_000, law=50_000)])
    fp("all wages are the pay, $60,000", [dict(wages=60_000, pay=60_000)])
    return out


def all_homes():
    out = named()
    out += [ky_random() for _ in range(700)]
    out += [il_random() for _ in range(450)]
    out += [fpp_random() for _ in range(450)]
    for n, h in enumerate(out):
        h["id"] = n
    return out


if __name__ == "__main__":
    for h in named():
        print(h["program"], "|", h["kind"], "|", h["law"])
    homes = all_homes()
    print(len(homes))
