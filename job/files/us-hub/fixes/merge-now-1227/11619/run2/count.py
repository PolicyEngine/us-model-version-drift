"""Tennessee families and the yearly child care aid of a state of the code against amounts worked out here from the rules.
count.py STATE works out one state; count.py compare compares MAIN and NOW. The rules below use nothing of the package."""
import json, math, random, sys
from collections import Counter, defaultdict

SEED, N = 11619, 1500
WAGES = "employment_income_before_lsr"
# Weekly state rates by provider type, tier and age group, from 10/1/2024 and from 10/1/2026 (state rate charts).
RATES = {
    ("CHILD_CARE_CENTER", "top"): ([260, 240, 208, 79], [295, 267, 239, 86]),
    ("CHILD_CARE_CENTER", "lower"): ([170, 160, 148, 75], [195, 180, 163, 75]),
    ("GROUP_HOME", "top"): ([215, 200, 184, 101], [215, 200, 193, 101]),
    ("GROUP_HOME", "lower"): ([143, 140, 133, 75], [150, 150, 148, 75]),
    ("FAMILY_HOME", "top"): ([200, 180, 163, 119], [200, 188, 173, 119]),
    ("FAMILY_HOME", "lower"): ([133, 126, 125, 79], [145, 145, 150, 90]),
}
POVERTY = {2023: (14580, 5140), 2024: (15060, 5380), 2025: (15650, 5500)}


def kid(age, charge=0, hours=0, **more):
    """True facts: charge is what a provider bills for this child in a year, hours the weekly hours of care that is really used."""
    return dict(age=age, charge=charge, hours=hours, **more)


def group(p):
    months = round(p["age"] * 12)
    return 0 if months < 13 else 1 if months < 31 else 2 if p["age"] < 6 else 3


def rate(p, home, year, month):
    when = year * 100 + month
    if when < 202410:
        return 0
    g = group(p)
    base = RATES[p.get("provider", "CHILD_CARE_CENTER"), home["tier"]][when >= 202610][g]
    r = base * (1.15 if g == 0 or (g == 1 and when < 202510) else 1) * (1.15 if p.get("disabled") else 1)
    return math.ceil(r / 2 - 1e-9) if p["hours"] < 20 and g < 3 else r


def covered(p, home):
    young = p["age"] < 13 or (p["age"] <= 18 and (p.get("disabled") or p.get("court")))
    return young and p.get("with_parent", True)


def law(home, year):
    """45 CFR 98.20, State Plan 2.2 and 3, the rate charts and the copay chart: per child the lesser of the bill and the rate, less the family copay."""
    out = []
    people = home["adults"] + home["kids"]
    income = sum(p.get("wages", 0) for p in people)
    for m in range(1, 13):
        paid = [p for p in home["kids"] if covered(p, home) and p["charge"] > 0 and p["hours"] > 0]
        if not (home.get("tanf") or home.get("active", True)):
            paid = []
        cap = sum(min(p["charge"] / 12, rate(p, home, year, m) * 52 / 12) for p in paid)
        weekly = math.floor(math.floor(income / 12 * 0.05 + 1e-9) / 4.3 + 1e-9)
        waived = home.get("tanf") or any(p.get("protective") for p in paid)
        if year * 100 + m < 202510 and year in POVERTY:
            first, more = POVERTY[year]
            waived = waived or income <= 1.5 * (first + more * (len(people) - 1))
        copay = 0 if waived or not paid else weekly / len(paid) * sum(0.5 if p["hours"] < 20 else 1 for p in paid) * 4.3
        out.append(max(cap - copay, 0) if year * 100 + m >= 202410 else 0)
    return out


def draw():
    r = random.Random(SEED)
    homes = []
    for n in range(N):
        year = r.choice([2024, 2025, 2026, 2026, 2027])
        two = r.random() < 1 / 3
        married = two and r.random() < 0.5
        tanf = r.random() < 0.2
        adults = []
        for i in range(2 if two else 1):
            adults.append(dict(age=r.randint(20, 48), wages=0 if tanf and i == 0 else 12 * (20 * r.randint(40, 95) + 7), hours=0 if tanf and i == 0 else 35))
        kids = []
        for _ in range(r.choice([1, 2, 2, 2, 3, 3, 4])):
            x = r.random()
            age = r.choice([0.25, 0.5, 0.75, 1.25, 1.5, 2, 2.25, 2.75]) if x < 0.18 else r.randint(3, 5) if x < 0.4 else r.randint(6, 12) if x < 0.8 else r.randint(13, 18)
            p = kid(age)
            if r.random() < (0.3 if age >= 17 else 0.07):
                p["disabled"] = True
            if age >= 13 and r.random() < 0.04:
                p["court"] = True
            special = p.get("disabled") or p.get("court")
            chance = 0.65 if age < 6 else 0.4 if age < 13 else 0.5 if special else 0.04
            if r.random() < chance:
                part = r.random() < (0.15 if age < 6 else 0.8)
                p["hours"] = r.choice([10, 12, 15]) if part else r.choice([25, 30, 40, 45])
                price = (13000 if age < 1 else 11500 if age < 2.6 else 10000 if age < 6 else 4500 if age < 13 else 7000) * (0.6 if part and age < 6 else 1)
                p["charge"] = 12 * round(price * r.uniform(0.5, 1.6) / 12)
                y = r.random()
                if y < 0.2 and age < 6:
                    p["provider"] = r.choice(["GROUP_HOME", "FAMILY_HOME"])
                p["schedule"] = "none" if r.random() < 0.06 else r.choice(["week", "days and hours"])
            elif age < 13 and r.random() < 0.1:
                p["hours"] = r.choice([10, 20, 30])   # free care: Head Start, a relative
                p["schedule"] = r.choice(["week", "none"])
                p["enters_zero"] = r.random() < 0.3
            kids.append(p)
        homes.append(dict(n=n, year=year, adults=adults, kids=kids, married=married, tanf=tanf, tier=r.choice(["top", "lower"]), itemizes=r.random() < 0.1))
    q = random.Random(SEED + 1)   # one way to enter the schedule in each family; some families say whose care the bill pays for
    for h in homes:
        h["how"] = q.choice(["week", "days and hours"])
        free = [p for p in h["kids"] if p["hours"] and not p["charge"] and p["schedule"] != "none"]
        for p in h["kids"]:
            if p["hours"] and p["schedule"] != "none":
                p["schedule"] = h["how"]
        h["assigns"] = bool(free) and any(p["charge"] for p in h["kids"]) and not h["itemizes"] and not any(p.get("enters_zero") for p in h["kids"]) and q.random() < 0.35
    return homes


def put_together(homes, year, style="pooled", returns="two", filler=None):
    """style: pooled = one bill for the family; itemized = every child's own charge."""
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    every = lambda v: {f"{year}-{m:02d}": v for m in range(1, 13)}
    for f in homes:
        n, names = f["n"], []
        for i, p in enumerate(f["adults"] + f["kids"]):
            name = f"h{n}p{i}"
            names.append(name)
            e = {"age": {year: p["age"]}}
            if p.get("wages"):
                e[WAGES] = {year: p["wages"]}
            if i < len(f["adults"]) and p.get("hours"):
                e["weekly_hours_worked_before_lsr"] = {year: p["hours"]}
            if p.get("disabled"):
                e["is_disabled"] = {year: True}
            if p.get("court"):
                e["is_under_court_supervision"] = {year: True}
            if p.get("protective"):
                e["receives_or_needs_protective_services"] = {year: True}
            if p.get("provider"):
                e["tn_ccap_provider_type"] = every(p["provider"])
            if i >= len(f["adults"]):
                e["is_in_k12_school"] = {year: p["age"] >= 6}   # everybody from 6 to 18 goes to school
                how = p.get("schedule", "week") if p["hours"] else "none"
                if how == "week":
                    e["childcare_hours_per_week"] = {year: p["hours"]}
                if how == "days and hours":
                    e["childcare_days_per_week"] = {year: 5}
                    e["childcare_hours_per_day"] = {year: p["hours"] / 5}
                if style == "itemized" and (p["charge"] or p["hours"]):
                    e["pre_subsidy_childcare_expenses"] = {year: p["charge"]}
                elif p.get("enters_zero") and p["charge"] == 0 and style != "no zeros":
                    e["pre_subsidy_childcare_expenses"] = {year: 0}
            if f.get("assigns") and i >= len(f["adults"]) and style == "pooled":
                e["shares_childcare_bill"] = {year: p["charge"] > 0}
            for key, value in p.get("entries", {}).items():
                e[key] = value if isinstance(value, dict) else {year: value}
            s["people"][name] = e
        k = len(f["adults"])
        if f.get("tax_units"):
            for j, members in enumerate(f["tax_units"]):
                s["tax_units"][f"h{n}t{j}"] = {"members": [names[x] for x in members]}
        elif k == 2 and not f["married"] and returns == "two":
            s["tax_units"].update({f"h{n}a": {"members": [names[0], *names[2:]]}, f"h{n}b": {"members": [names[1]]}})
        else:
            s["tax_units"][f"h{n}a"] = {"members": names}
        couples = f.get("couples") or ([[0, 1]] if f.get("married") else [])
        paired = {x for c in couples for x in c}
        pairs = [[names[x] for x in c] for c in couples] + [[names[x]] for x in range(len(names)) if x not in paired]
        s["marital_units"].update({f"h{n}m{i}": {"members": x} for i, x in enumerate(pairs)})
        s["families"][f"h{n}f"] = {"members": names}
        unit = {"members": names, "is_tanf_enrolled": every(bool(f.get("tanf")))}
        if style != "itemized":
            unit["spm_unit_pre_subsidy_childcare_expenses"] = {year: f.get("bill", sum(p["charge"] for p in f["kids"]))}
        if f.get("active_by_entry"):
            unit["meets_ccdf_activity_test"] = {year: True}
        s["spm_units"][f"h{n}s"] = unit
        s["households"][f"h{n}h"] = {"members": names, "state_code": {year: "TN"}, "county_str": {year: "DAVIDSON_COUNTY_TN" if f["tier"] == "top" else "LAKE_COUNTY_TN"}}
    return s


A = dict(age=30, wages=24084, hours=35)     # 2,007 a month
B = dict(age=32, wages=18084, hours=35)
NONE = dict(age=30)


def home(label, adults, kids, by_hand=None, **more):
    return dict(dict(label=label, adults=adults, kids=kids, by_hand=by_hand, married=False, tier="top", tanf=False), **more)


def named():
    """Homes one by one. by_hand is the yearly amount worked out on paper where it is given; else law() above gives it."""
    F, S = dict(tanf=True), kid(3)
    c = lambda charge, **m: kid(4, charge, 40, **m)
    cap = 208 * 52   # 10,816.00 a year for a preschooler, before October 2026
    H = [
        home("lone parent, wages 24,084, child of 4 in care for 9,000, child of 3 at home", [A], [c(9000), S]),
        home("the same, Families First", [NONE], [c(9000), S], 9000, **F),
        home("lone parent, Families First, only child of 4 in care for 9,000", [NONE], [c(9000)], 9000, **F),
        home("lone parent, Families First, child of 4 in care for 6,000, children of 8 and 15 at home", [NONE], [c(6000), kid(8), kid(15)], 6000, **F),
        home("lone parent, Families First, children of 4 and 2 in care for 6,000 each, child of 8 at home", [NONE], [c(6000), kid(2, 6000, 40), kid(8)], 12000, **F),
        home("single person of 35 with wages, no child", [dict(A, age=35)], [], 0),
        home("couple, one earner, child of 4 in care for 9,000, child of 3 at home", [A, NONE], [c(9000), S], 0, married=True, active=False),
        home("couple, two earners, child of 4 in care for 9,000, child of 3 at home", [A, B], [c(9000), S], married=True),
        home("unmarried parents on two returns, both work, child of 4 in care for 9,000, child of 3 at home", [A, B], [c(9000), S]),
        home("unmarried parents on one return, both work, child of 4 in care for 9,000, child of 3 at home", [A, B], [c(9000), S], tax_units=[[0, 1, 2, 3]]),
        home("grandparent of 70 with Social Security, Families First for the children, child of 4 in care for 9,000, child of 8 at home", [dict(age=70, entries={"social_security_retirement": 14400})], [c(9000), kid(8)], 9000, **F),
        home("grandparents of 70 and 60, Families First for the children, child of 4 in care for 9,000, child of 8 at home", [dict(age=70, entries={"social_security_retirement": 14400}), dict(age=60)], [c(9000), kid(8)], 9000, married=True, **F),
        home("person of 70 with Social Security alone", [dict(age=70, entries={"social_security_retirement": 14400})], [], 0),
        home("parent on SSI, Families First for the children, child of 4 in care for 9,000, child of 8 at home", [dict(age=35, disabled=True, entries={"meets_ssi_disability_criteria": True})], [c(9000), kid(8)], 9000, **F),
        home("widow of 62 with a survivor's pension who works, child of 4 in care for 9,000, child of 8 at home", [dict(A, age=62, entries={"social_security_survivors": 9600})], [c(9000), kid(8)]),
        home("aunt, Families First for the children, child of 4 in care for 9,000, child of 8 at home, the aunt files alone", [dict(age=40)], [c(9000), kid(8)], 9000, tax_units=[[0], [1, 2]], **F),
        home("lone parent, child of 4 in care for 9,000, child of 8 at home, grown child of 20 who files alone", [A, dict(age=20, wages=6084, hours=35)], [c(9000), kid(8)], tax_units=[[0, 2, 3], [1]]),
        home("mother of 17 in school with a baby in care for 12,000, Families First", [dict(age=17, entries={"is_in_k12_school": True})], [kid(0.5, 12000, 40)], 12000, **F),
        home("child of 4 in care for 9,000 who needs protective services, child of 8 at home, wages 24,084", [A], [c(9000, protective=True), kid(8)], 9000),
        # the 18-year-olds
        home("Families First, court-supervised 18-year-old in care for 6,000, child of 8 at home", [dict(age=45)], [kid(18, 6000, 30, court=True), kid(8)], None, **F),
        home("Families First, disabled 18-year-old in care for 3,000, child of 4 in care for 3,000", [dict(age=45)], [kid(18, 3000, 30, disabled=True), c(3000)], None, **F),
        home("Families First, only a disabled 18-year-old in care for 3,000", [dict(age=45)], [kid(18, 3000, 30, disabled=True)], None, **F),
        home("Families First, disabled 19-year-old and child of 4, each in care for 6,000", [dict(age=45)], [kid(19, 6000, 30, disabled=True, entries={}), c(6000)], 6000, **F),
        home("Families First, 18-year-old without a disability in an after-school club that is billed 1,200, child of 4 in care for 6,000", [dict(age=45)], [kid(18, 1200, 10), c(6000)], 6000, **F),
        home("disabled 18-year-old in care for 3,000 who lives only with a spouse of 25", [dict(age=25, wages=24084, hours=35)], [kid(18, 3000, 30, disabled=True, with_parent=False, wages=0)], 0, couples=[[0, 1]], active_by_entry=True),
        home("disabled 18-year-old in care for 3,000 with a spouse of 25 and their baby at home", [dict(age=25, wages=24084, hours=35)], [kid(18, 3000, 30, disabled=True, with_parent=False), kid(0.5)], 0, couples=[[0, 1]], active_by_entry=True),
        # ages
        home("Families First, child of 12 in care for 3,600, child of 3 at home", [NONE], [kid(12, 3600, 15), S], 3600, **F),
        home("Families First, child of 13 in care for 3,600, child of 3 at home", [NONE], [kid(13, 3600, 15), S], 0, **F),
        home("Families First, child of 4 in care for 6,000 and child of 14 in care for 3,000", [NONE], [c(6000), kid(14, 3000, 15)], 6000, **F),
        home("Families First, children of 4 and 14, each in care for 4,500, child of 8 at home", [NONE], [c(4500), kid(14, 4500, 15), kid(8)], 4500, **F),
        home("Families First, child of 4 in care for 6,000, child of 17 at home", [NONE], [c(6000), kid(17)], 6000, **F),
        home("Families First, child of 4 in care for 6,000, child of 18 at home", [NONE], [c(6000), kid(18)], 6000, **F),
        # the limit of 208 a week, 10,816 a year, with a sibling at home
        home("Families First, bill a cent below the yearly limit, child of 3 at home", [NONE], [c(cap - 0.01), S], None, **F),
        home("Families First, bill at the yearly limit, child of 3 at home", [NONE], [c(cap), S], None, **F),
        home("Families First, bill a cent above the yearly limit, child of 3 at home", [NONE], [c(cap + 0.01), S], None, **F),
        home("Families First, bill at twice the yearly limit, child of 3 at home", [NONE], [c(2 * cap), S], None, **F),
        home("Families First, bill a cent above twice the yearly limit, child of 3 at home", [NONE], [c(2 * cap + 0.01), S], None, **F),
        # the schedule entries, one at a time
        home("Families First, no schedule entered for anybody, child of 4 in care for 6,000, child of 3 at home", [NONE], [c(6000, schedule="none"), S], 6000, **F),
        home("Families First, zero hours entered for the child of 3 at home, child of 4 in care for 6,000", [NONE], [c(6000), kid(3, entries={"childcare_hours_per_week": 0, "childcare_attending_days_per_month": 0})], 6000, **F),
        home("Families First, a schedule and no bill", [NONE], [c(0), S], 0, bill=0, **F),
        # the same entries, two readings
        home("PAIR 1a: children of 4 and 8 in care for 6,000 each, schedule of the 8-year-old left out, Families First", [NONE], [c(6000), kid(8, 6000, 15, schedule="none")], None, **F),
        home("PAIR 1b: the same entries, only the child of 4 is in care and costs 12,000", [NONE], [c(12000), kid(8)], None, **F),
        home("PAIR 2a: children of 4 and 8 in care, 11,000 and 1,000, child of 3 at home, Families First", [NONE], [c(11000), kid(8, 1000, 15), S], None, **F),
        home("PAIR 2b: the same entries, 6,000 each", [NONE], [c(6000), kid(8, 6000, 15), S], None, **F),
        home("PAIR 3a: child of 4 in care for 6,000, child of 3 in free care for 20 hours, no zero entered, Families First", [NONE], [c(6000), kid(3, 0, 20)], 6000, **F),
        home("PAIR 3b: the same entries, 3,000 each", [NONE], [c(3000), kid(3, 3000, 20)], 6000, **F),
        home("PAIR 4a: child of 4 in care for 9,000, child of 14 in a free club for 10 hours, Families First", [NONE], [c(9000), kid(14, 0, 10)], 9000, **F),
        home("PAIR 4b: the same entries, 4,500 each", [NONE], [c(4500), kid(14, 4500, 10)], 4500, **F),
    ]
    # Entries of a normally calculated amount: each home in a run of its own.
    ALONE = [
        home("Families First, care entered as hours a day only, child of 3 at home", [NONE], [kid(4, 6000, 40, schedule="none", entries={"childcare_hours_per_day": 8}), S], 6000, **F),
        home("Families First, care entered as days a week only, child of 3 at home", [NONE], [kid(4, 6000, 40, schedule="none", entries={"childcare_days_per_week": 5}), S], 6000, **F),
        home("Families First, care entered as days a month only, child of 3 at home", [NONE], [kid(4, 6000, 40, schedule="none", entries={"childcare_attending_days_per_month": 21}), S], 6000, **F),
        home("child of 4 in care for 6,000, zero entered for the child of 3 in free care, Families First", [NONE], [c(6000), kid(3, 0, 20, enters_zero=True)], 6000, **F),
        home("child of 4 with an own charge of 6,000, child of 3 at home, Families First", [NONE], [c(6000, entries={"pre_subsidy_childcare_expenses": 6000}), S], 6000, bill=0, **F),
        home("own charges of 2,400 for the child of 4 and 3,600 for a child of 14, Families First", [NONE], [c(2400, entries={"pre_subsidy_childcare_expenses": 2400}), kid(14, 3600, 15, entries={"pre_subsidy_childcare_expenses": 3600})], 2400, bill=0, **F),
        home("own charge of 6,000 for the child of 4 and the same 6,000 as the family's bill, child of 3 at home, Families First", [NONE], [c(6000, entries={"pre_subsidy_childcare_expenses": 6000}), S], 6000, **F),
        home("children of 4 and 8 in care, the bill of 9,000 assigned to the child of 4 (shares_childcare_bill), the other's care is free, Families First", [NONE], [c(9000, entries={"shares_childcare_bill": True}), kid(8, 0, 15, entries={"shares_childcare_bill": False})], 9000, **F),
        home("children of 4 and 3 in care, the bill of 9,000 assigned to the child of 4 (shares_childcare_bill), the other's care is free, Families First", [NONE], [c(9000, entries={"shares_childcare_bill": True}), kid(3, 0, 20, entries={"shares_childcare_bill": False})], 9000, **F),
        home("children of 4 and 3 in care, the bill of 20,000 assigned to the child of 4 (shares_childcare_bill), the other's care is free, Families First", [NONE], [c(20000, entries={"shares_childcare_bill": True}), kid(3, 0, 40, entries={"shares_childcare_bill": False})], None, **F),
    ]
    for i, h in enumerate(H + ALONE):
        h["n"] = i
    return H, ALONE


def fill(system, situation, year):
    """Every plain entry that a home leaves out gets its default for the year, as the web service does."""
    from enum import Enum

    n = 0
    for v in system.variables.values():
        if v.definition_period not in ("year", "month", "eternity") or not v.is_input_variable() or "_data_year" in v.name:
            continue
        default = v.default_value.name if v.value_type is Enum else v.default_value
        if not isinstance(default, (int, float, bool, str)):
            continue
        for x in situation.get(v.entity.plural, {}).values():
            if v.name not in x:
                x[v.name] = {year: default}
                n += 1
    return n


OTHERS = ["child_care_subsidies", "childcare_expenses", "snap", "tanf", "income_tax", "household_net_income"]


def work(state):
    import numpy as np
    from policyengine_us import CountryTaxBenefitSystem, Simulation

    system = CountryTaxBenefitSystem()
    out = {"random": {}, "named": {}, "others": {}}

    def pay(s, year):
        return np.array([s.calculate("tn_ccap", f"{year}-{m:02d}") for m in range(1, 13)], dtype=float)

    def store(kind, homes, year, others=False, **how):
        ways = {h.get("how") for h in homes}
        if len(ways) > 1:   # core gives 0 hours a week to everybody else once one family enters them
            for way in sorted(ways):
                store(kind, [h for h in homes if h.get("how") == way], year, others, **how)
            return
        if not homes:
            return
        s = Simulation(situation=put_together(homes, year, **how))
        p = pay(s, year)
        extra = {v: np.asarray(s.calculate(v, year), dtype=float) for v in OTHERS} if others else {}
        copay = sum(np.asarray(s.calculate("tn_ccap_copay", f"{year}-{m:02d}"), dtype=float) for m in range(1, 13))
        for i, h in enumerate(homes):
            out["random"][f"{kind}|{h['n']}"] = dict(pay=[round(float(x), 4) for x in p[:, i]], copay=round(float(copay[i]), 2), **{v: round(float(e[i]), 2) for v, e in extra.items() if len(e) == len(homes)})
        print(state, year, kind, len(homes), "families, average", round(float(p.sum(axis=0).mean()), 2), flush=True)

    homes = draw()
    for year in (2024, 2025, 2026, 2027):
        mine = [h for h in homes if h["year"] == year]
        zero = lambda h: any(p.get("enters_zero") for p in h["kids"])
        item = [h for h in mine if h["itemizes"]]
        zeros = [h for h in mine if not h["itemizes"] and zero(h)]
        plain = [h for h in mine if not h["itemizes"] and not zero(h) and not h["assigns"]]
        store("as entered", [h for h in mine if h["assigns"]], year, others=True)
        store("as entered", plain, year, others=True)
        store("as entered", zeros, year, others=True)
        store("as entered", item, year, others=True, style="itemized")
        store("every charge entered", mine, year, style="itemized")
        store("one return", [h for h in plain if len(h["adults"]) == 2 and not h["married"]], year, returns="one")
        store("one return", [h for h in item if len(h["adults"]) == 2 and not h["married"]], year, returns="one", style="itemized")
    H, ALONE = named()
    for year in (2023, 2024, 2025, 2026, 2027):
        s = Simulation(situation=put_together(H, year))
        p = pay(s, year)
        extra = {v: np.asarray(s.calculate(v, year), dtype=float) for v in OTHERS} if year == 2026 else {}
        for i, h in enumerate(H):
            out["named"][f"{h['n']}|{year}"] = dict(pay=[round(float(x), 4) for x in p[:, i]], **{v: round(float(e[i]), 2) for v, e in extra.items()})
        for h in ALONE:
            s = Simulation(situation=put_together([h], year))
            out["named"][f"{h['n']}|{year}"] = dict(pay=[round(float(x), 4) for x in pay(s, year)[:, 0]], **({v: round(float(s.calculate(v, year).sum()), 2) for v in OTHERS} if year == 2026 else {}))
    for h in [H[0], H[1], H[4], H[8], H[19], H[20], H[38], *ALONE]:
        situation = put_together([h], 2026)
        filled = fill(system, situation, 2026)
        s = Simulation(situation=situation)
        out["named"][f"{h['n']}|filled"] = dict(pay=[round(float(x), 4) for x in pay(s, 2026)[:, 0]], filled=filled)
    json.dump(out, open(f"/tmp/count-{state}.json", "w"))


def kind_of(h):
    kids = h["kids"]
    said = [p for p in kids if p["hours"] and p.get("schedule", "week") != "none"]
    paid = [p for p in kids if p["charge"] > 0]
    home_ = [p for p in kids if not p["hours"] and p["age"] < 18]
    if h["itemizes"]:
        return "every charge entered"
    if any(p["charge"] > 0 and p.get("schedule", "week") == "none" for p in kids):
        return "schedule of a child in paid care left out"
    if h.get("assigns"):
        return "bill assigned with shares_childcare_bill, free care for another child"
    if any(p.get("enters_zero") for p in kids):
        return "zero entered for free care"
    if any(p["hours"] and not p["charge"] and p.get("schedule") != "none" for p in kids):
        return "free care with a schedule, no zero entered"
    if any(p["age"] >= 18 and p["charge"] > 0 for p in kids):
        return "18-year-old in paid care"
    if any(p["charge"] > 0 and not covered(p, h) for p in kids):
        return "a child outside the program in paid care"
    return f"{'one child' if len(paid) == 1 else 'two or more children' if paid else 'nobody'} in paid care, {'a sibling' if home_ else 'no sibling'} at home"


def compare():
    st = {s: json.load(open(f"/tmp/count-{s}.json")) for s in ("MAIN", "NOW")}
    homes = draw()
    main, now = st["MAIN"]["random"], st["NOW"]["random"]
    show = lambda h: json.dumps(dict(year=h["year"], tier=h["tier"], tanf=h["tanf"], wages=[a["wages"] for a in h["adults"]], married=h["married"], kids=[{k: v for k, v in p.items() if v not in (0, None, False)} for p in h["kids"]]))
    res = defaultdict(Counter)
    most = defaultdict(lambda: {"nearer": (0, None), "further": (0, None)})
    total = defaultdict(lambda: [0.0, 0.0])
    further, copay_off, by_law_paid = [], 0, 0
    exact_all = Counter()
    for h in homes:
        n, law_ = h["n"], sum(law(h, h["year"]))
        a, b = (sum(x[f"as entered|{n}"]["pay"]) for x in (main, now))
        ia, ib = (sum(x[f"every charge entered|{n}"]["pay"]) for x in (main, now))
        exact_all["itemized: now is main" if abs(ia - ib) < 0.02 else "itemized: now is not main"] += 1
        exact_all["itemized: now is the law" if abs(ib - law_) < 1 else "itemized: now is not the law"] += 1
        if abs(ib - law_) >= 1 and exact_all["itemized: now is not the law"] <= 400 and all(p.get("schedule") != "none" for p in h["kids"] if p["charge"]):
            print("ITEMIZED OFF", n, show(h), "law", round(law_, 2), "main", round(ia, 2), "now", round(ib, 2), "copay of the model", now[f"every charge entered|{n}"]["copay"])
        by_law_paid += law_ > 0
        k = kind_of(h)
        gap = abs(b - law_) - abs(a - law_)
        what = "not moved" if abs(b - a) < 0.02 else "one dollar or less" if abs(b - a) <= 1 else "same distance" if abs(gap) < 0.02 else "nearer" if gap < 0 else "further"
        for key in (k, "ALL"):
            res[key][what] += 1
            res[key]["right on main"] += abs(a - law_) < 1
            res[key]["right now"] += abs(b - law_) < 1
            total[key][0] += abs(a - law_)
            total[key][1] += abs(b - law_)
            if what in ("nearer", "further") and abs(gap) > most[key][what][0]:
                most[key][what] = (abs(gap), (n, round(a, 2), round(b, 2), round(law_, 2), show(h)))
        if what == "further":
            further.append((gap, n, k, a, b, law_, ia, ib, h))
    print("families drawn:", len(homes), "| with aid by law:", by_law_paid, "| by year:", dict(Counter(h["year"] for h in homes)), "| two adults:", sum(len(h["adults"]) == 2 for h in homes), "| unmarried:", sum(len(h["adults"]) == 2 and not h["married"] for h in homes))
    print("with every charge entered:", dict(exact_all), "| families with a paid child whose schedule is left out:", sum(any(p["charge"] and p.get("schedule") == "none" for p in h["kids"]) for h in homes))
    for key in sorted(res, key=lambda x: (x != "ALL", x)):
        print("KIND", key, dict(res[key]), "| distance from the law", round(total[key][0]), "->", round(total[key][1]))
        for what in ("nearer", "further"):
            if most[key][what][1]:
                n, a, b, l, text = most[key][what][1]
                print(f"   largest {what} {most[key][what][0]:.2f}: n {n} main {a} now {b} law {l} {text}")
    for year in (2024, 2025, 2026, 2027):
        c = Counter()
        for h in homes:
            if h["year"] == year:
                l = sum(law(h, year)); a, b = (sum(x[f"as entered|{h['n']}"]["pay"]) for x in (main, now)); g = abs(b - l) - abs(a - l)
                c["not moved" if abs(a - b) <= 1 else "nearer" if g < -0.02 else "further" if g > 0.02 else "same"] += 1
        print("YEAR", year, dict(c))
    diff = Counter()
    for h in homes:
        key = f"one return|{h['n']}"
        if key in main:
            for state, x in (("main", main), ("now", now)):
                diff[f"{state}: {'same' if abs(sum(x[key]['pay']) - sum(x['as entered|' + str(h['n'])]['pay'])) < 0.02 else 'different'} on one return and on two"] += 1
    print("UNMARRIED", dict(diff))
    other = Counter()
    for h in homes:
        a, b = main[f"as entered|{h['n']}"], now[f"as entered|{h['n']}"]
        moved = abs(sum(a["pay"]) - sum(b["pay"])) >= 0.02
        for v in OTHERS:
            if v in a and v in b and abs(a[v] - b[v]) > 0.02:
                other[f"{v} moves {'with' if moved else 'WITHOUT'} the child care aid"] += 1
                if v != "child_care_subsidies":
                    other[f"{v} {'up' if b[v] > a[v] else 'down'}"] += 1
    print("OTHER RESULTS", dict(other))
    print("FURTHER", len(further))
    for gap, n, k, a, b, l, ia, ib, h in sorted(further, key=lambda x: -x[0])[:60]:
        print(f"F {gap:.2f} | n {n} | {k} | main {a:.2f} now {b:.2f} law {l:.2f} | every charge entered: main {ia:.2f} now {ib:.2f} | {show(h)}")
    H, ALONE = named()
    a_, b_ = st["MAIN"]["named"], st["NOW"]["named"]
    for h in H + ALONE:
        line = []
        for year in (2023, 2024, 2025, 2026, 2027):
            l = law(h, year)
            x, y = a_[f"{h['n']}|{year}"]["pay"], b_[f"{h['n']}|{year}"]["pay"]
            line.append(f"{year}: {sum(x):.2f} / {sum(y):.2f} / {sum(l):.2f}")
        k = f"{h['n']}|2026"
        print("HOME", h["n"], h["label"], "| by hand 2026", h["by_hand"], "| main / now / law", "; ".join(line))
        x, y = a_[k], b_[k]
        if any(abs(x[v] - y[v]) > 0.02 for v in OTHERS):
            print("     2026 others main -> now:", {v: (x[v], y[v]) for v in OTHERS if abs(x[v] - y[v]) > 0.02})
        k = f"{h['n']}|filled"
        if k in b_:
            print("     blanks filled 2026: main", round(sum(a_[k]["pay"]), 2), "now", round(sum(b_[k]["pay"]), 2), "entries filled", b_[k]["filled"])
    for year in (2024, 2025, 2026):
        x, y, l = a_[f"0|{year}"]["pay"], b_[f"0|{year}"]["pay"], law(H[0], year)
        print("MONTHS of home 0", year, "main", x, "now", y, "law", [round(v, 2) for v in l])


if __name__ == "__main__":
    if sys.argv[1] == "check":
        homes = draw()
        print(Counter(kind_of(h) for h in homes), sum(sum(law(h, h["year"])) for h in homes) / len(homes))
        H, ALONE = named()
        for h in H + ALONE:
            l = [round(sum(law(h, y)), 2) for y in (2023, 2024, 2025, 2026, 2027)]
            put_together([h], 2026)
            print(h["n"], h["label"], h["by_hand"], l, "" if h["by_hand"] is None or abs(h["by_hand"] - l[3]) < 0.01 else "<<<<<")
    else:
        compare() if sys.argv[1] == "compare" else work(sys.argv[1])
