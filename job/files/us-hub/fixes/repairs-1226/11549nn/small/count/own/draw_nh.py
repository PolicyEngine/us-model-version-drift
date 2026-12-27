"""Own draw: adult dependents that the first count left out. Lawful amount from He-C 6910 worked out here, nothing from the model."""
import random
G = {2025: (15650, 5500), 2026: (15960, 5680)}
R = {2: (317.26, 245.62, 122.81), 4: (280.0, 216.78, 108.39), 9: (236.25, 182.90, 91.45)}


def limit(size, year):
    first, more = G[year]
    return first + more * (size - 1)


def law(income, size, hours, kids):
    total, cents = 0.0, round(income * 100)
    for month in range(1, 13):
        g = limit(size, 2025 if month < 7 else 2026)
        share = 0.0 if cents <= g * 100 else 5.0 if cents <= g * 138 else income * 0.07 / 12 / 4.33
        for age, bill in kids:
            lv = 0 if hours > 30 else 1 if hours > 15 else 2
            if age == 9 and lv == 0 and month not in (7, 8):
                lv = 1
            total += max(min(bill, R[age][lv]) - share / len(kids), 0) * 52 / 12
    return total


def draw(seed):
    r = random.Random(seed)
    out = []

    def one(kind, gap, dep_age, partner, income=False, entry=None, grandparent=False):
        kids = [(r.choice((2, 4, 9, 9)), r.choice((150, 200, 250, 300, 340))) for _ in range(r.choice((1, 1, 2, 3)))]
        size = 2 + len(kids)
        base = size - 1 if partner and r.random() < 0.5 else size
        w = round(limit(base, r.choice((2025, 2026))) * r.choice((1, 1.38)) + r.uniform(-600, 600), 2) if r.random() < 0.5 else round(r.uniform(9000, 68000), 2)
        ss = round(r.uniform(600, 14000), 2) if income else 0
        hours = r.choice((r.randint(31, 50), r.randint(31, 50), r.randint(31, 50), 30.5))
        if partner:
            amount = law(w, size - 1, hours, kids)
        elif grandparent:
            amount = law(w, size, hours, kids)
        else:
            amount = law(w + ss, size, hours, kids)
        out.append(dict(kind=kind, mother=dep_age + gap, dep=dep_age, w=w, ss=ss, hours=hours, kids=kids, entry=entry, law=amount))

    n = 400
    for _ in range(n):
        a = r.randint(20, 50); one("A partner, no income, gap under 13", r.randint(max(-8, 20 - a), 12), a, True)
    for _ in range(n):
        one("B partner, no income, 13 to 22 younger", r.randint(13, 22), r.randint(18, 35), True)
    for _ in range(n):
        one("C partner, no income, 23 to 35 younger", r.randint(23, 35), r.randint(18, 30), True)
    for _ in range(n):
        one("D grown child, no income, 13 to 22 younger", r.randint(13, 22), r.randint(18, 30), False)
    for _ in range(n):
        one("E grown child, no income, 23 to 40 younger", r.randint(23, 40), r.randint(18, 25), False)
    for _ in range(n):
        a = r.randint(40, 70); one("F partner, no income, with the partner entry", r.randint(-8, 12), r.randint(28, 45), True, entry="partner")
    for _ in range(n):
        m = r.randint(22, 45); d = m + r.randint(13, 25); one("G partner with income, 13 to 25 older", m - d, d, True, income=True)
    for _ in range(n):
        m = r.randint(22, 45); d = m + r.randint(16, 35); one("H grandparent with income, 16 to 35 older", m - d, d, False, income=True, grandparent=True)
    # After the 3,200: the same two kinds without income.
    for _ in range(n):
        m = r.randint(22, 45); d = m + r.randint(13, 25); one("I partner, no income, 13 to 25 older", m - d, d, True)
    for _ in range(n):
        m = r.randint(22, 45); d = m + r.randint(16, 35); one("J grandparent, no income, 16 to 35 older", m - d, d, False, grandparent=True)
    return out


def situation(homes):
    s = {k: {} for k in ("people", "tax_units", "spm_units", "families", "marital_units", "households")}
    for i, h in enumerate(homes, 1):
        b = i * 10
        ppl = {f"m{i}": dict(age=h["mother"], employment_income=h["w"], weekly_hours_worked_before_lsr=h["hours"], is_tax_unit_head=True, is_tax_unit_spouse=False, is_tax_unit_dependent=False, person_id=b + 1),
               f"d{i}": dict(age=h["dep"], social_security=h["ss"], is_tax_unit_head=False, is_tax_unit_spouse=False, is_tax_unit_dependent=True, person_id=b + 2, is_unmarried_partner_of_household_head=h["entry"] == "partner")}
        for j, (age, bill) in enumerate(h["kids"]):
            ppl[f"k{i}_{j}"] = dict(age=age, is_tax_unit_head=False, is_tax_unit_spouse=False, is_tax_unit_dependent=True, person_id=b + 3 + j, parent_1_id=b + 1, parent_2_id=b + 9, pre_subsidy_childcare_expenses=bill * 52)
        every = {"employment_income": 0, "weekly_hours_worked_before_lsr": 0, "social_security": 0, "parent_1_id": 0, "parent_2_id": 0, "pre_subsidy_childcare_expenses": 0, "is_unmarried_partner_of_household_head": False}
        for n, p in ppl.items():
            s["people"][n] = {k: {2026: v} for k, v in {**every, **p}.items()}
            s["marital_units"][f"u{n}"] = {"members": [n]}
        for group, tag in (("tax_units", "t"), ("spm_units", "s"), ("families", "f")):
            s[group][f"{tag}{i}"] = {"members": list(ppl)}
        s["households"][f"h{i}"] = {"members": list(ppl), "state_code": {2026: "NH"}}
    return s
