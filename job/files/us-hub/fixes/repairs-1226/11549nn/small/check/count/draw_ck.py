"""Second draw, written for the check: families in New Hampshire with an adult dependent. The lawful amount comes from He-C 6910, nothing from the model."""
import random

GUIDE = {2025: {n: 15650 + 5500 * (n - 1) for n in range(1, 12)}, 2026: {n: 15960 + 5680 * (n - 1) for n in range(1, 12)}}
WEEKLY = {"toddler": {"full": 317.26, "half": 245.62}, "preschool": {"full": 280.00, "half": 216.78}, "school": {"full": 236.25, "half": 182.90}}
BAND = {2: "toddler", 4: "preschool", 5: "preschool", 7: "school", 9: "school", 11: "school"}


def weekly_share(cents, people, month):
    """He-C 6910.18(a), (b) and (e), with whole cents."""
    guide = 100 * GUIDE[2026 if month >= 7 else 2025][people]
    if cents <= guide:
        return 0.0
    if 100 * cents <= 138 * guide:
        return 5.0
    return cents / 100 / 12 * 0.07 / 4.33


def lawful(income, people, kids):
    """All parents work more than 30 hours. A child is (age, weekly bill, disability)."""
    cents, year = int(round(income * 100)), 0.0
    for month in range(1, 13):
        share = weekly_share(cents, people, month) / len(kids)
        for age, bill, disabled in kids:
            full = age < 6 or month in (7, 8)
            rate = WEEKLY[BAND[age]]["full" if full else "half"]
            week = max(min(bill, rate) - share, 0.0) + (0 if not disabled else 100 if full else 75)
            year += week * 52 / 12
    return year


def draw(seed, n):
    r = random.Random(seed)
    homes = []

    def kids():
        return [(r.choice((2, 4, 5, 7, 9, 11)), r.choice((140, 190, 235, 260, 310, 360)), r.random() < 0.1) for _ in range(r.choice((1, 1, 2, 2, 3)))]

    def money(size):
        if r.random() < 0.55:
            return round(GUIDE[r.choice((2025, 2026))][size] * r.choice((1.0, 1.38)) + r.uniform(-500, 500), 2)
        return round(r.uniform(10000, 66000), 2)

    def hours():
        return r.choice((30.25, 30.5, 31, 35, 40, 40, 44, 52))

    def add(kind, filers, others, children, in_law, counted):
        """filers: (age, wages, hours). others: (age, social security, entry). in_law: people in the family by the rule."""
        homes.append(dict(kind=kind, filers=filers, others=others, kids=children, law=lawful(counted, in_law, children)))

    def one(kind, gap, role, ss=False, entry=None):
        """One mother and one adult dependent, gap = mother's age minus the dependent's."""
        for _ in range(n):
            g = r.randint(*gap)
            low, high = max(20, 18 + g), min(64, 95 + g)
            mother = r.randint(low, max(low, min(high, 50 if g < 23 else 60)))
            children = kids()
            model_size = 2 + len(children)
            law_size = model_size - (role == "partner")
            w = money(r.choice((law_size, model_size)))
            s = round(r.uniform(400, 15000), 2) if ss else 0
            add(kind, [(mother, w, hours())], [(mother - g, s, entry)], children, law_size, w + (s if role == "child" else 0))

    one("01 partner, no income, 12 younger to 12 older", (-12, 12), "partner")
    one("02 partner, no income, 13 to 22 younger", (13, 22), "partner")
    one("03 grown child, no income, 13 to 22 younger", (13, 22), "child")
    one("04 partner, no income, 23 to 35 younger", (23, 35), "partner")
    one("05 grown child, no income, 23 to 40 younger", (23, 40), "child")
    one("06 partner, no income, 13 to 25 older", (-25, -13), "partner")
    one("07 grandparent, no income, 13 to 35 older", (-35, -13), "grandparent")
    one("08 partner with income, 13 to 25 older", (-25, -13), "partner", ss=True)
    one("09 grandparent with income, 13 to 35 older", (-35, -13), "grandparent", ss=True)
    one("10 partner with income, 12 younger to 12 older", (-12, 12), "partner", ss=True)
    one("11 partner, no income, 13 to 35 younger, entered as partner", (13, 35), "partner", entry="partner")
    one("12 partner, no income, 13 to 35 younger, entered as not related", (13, 35), "partner", entry="unrelated")
    one("13 partner, no income, 13 to 35 younger, own id names a parent elsewhere", (13, 35), "partner", entry="elsewhere")
    one("14 partner, no income, 13 to 25 older, entered as partner", (-25, -13), "partner", entry="partner")
    one("15 grown child, no income, 5 to 40 younger, own id names the mother", (5, 40), "child", entry="mother")
    one("16 grown child with income, 5 to 40 younger, own id names the mother", (5, 40), "child", ss=True, entry="mother")
    for _ in range(n):  # both parents on one return, and the sister or brother of one of them
        a, b = r.randint(24, 48), r.randint(24, 48)
        c = kids(); w = money(r.choice((2, 3)) + len(c)); part = round(w * r.uniform(0.3, 0.7), 2)
        uncle = max(18, max(a, b) + r.randint(-12, 12))
        add("17 two parents and an uncle or aunt without income near in age", [(a, part, hours()), (b, round(w - part, 2), hours())], [(uncle, 0, None)], c, 2 + len(c), w)
    for _ in range(n):  # a grown child of the older spouse, near in age to the younger spouse
        a = r.randint(38, 60); young = r.randint(18, min(26, a - 13)); b = r.randint(max(22, young), a)
        c = kids(); w = money(3 + len(c)); part = round(w * r.uniform(0.3, 0.7), 2)
        add("18 two parents and a grown child without income of the older one", [(a, part, hours()), (b, round(w - part, 2), hours())], [(young, 0, None)], c, 3 + len(c), w)
    for _ in range(n):  # a grown child and a partner, both dependents without income
        a = r.randint(38, 58); c = kids(); w = money(2 + len(c))
        add("19 mother, grown child and partner near in age, both without income", [(a, w, hours())], [(r.randint(18, min(24, a - 13)), 0, None), (a + r.randint(-12, 12), 0, None)], c, 2 + len(c), w)
    for _ in range(n):
        c = kids(); two = r.random() < 0.5; w = money(1 + two + len(c))
        filers = [(r.randint(20, 50), w, hours())] if not two else [(r.randint(20, 50), round(w * 0.6, 2), hours()), (r.randint(20, 50), round(w - round(w * 0.6, 2), 2), hours())]
        add("20 one or two parents, no adult dependent", filers, [], c, len(filers) + len(c), w)
    return homes


def hand():
    """Households worked out by hand: name, main, now, by law, month or None, home."""
    nine, four = [(9, 250, False)], [(4, 250, False)]
    m = lambda age, w, h=40: [(age, w, h)]
    rows = []
    for w, main, now in ((26650.00, 13000, 13000), (26650.01, 13000, 12870), (27320.00, 13000, 12870), (27320.01, 13000, 12740),
                         (36777.00, 12740, 12740), (36777.01, 12740, 11581.81), (37701.60, 12740, 11549.43), (37701.61, 12740, 10358.86)):
        rows.append((f"grown child 13 years younger, wages {w:.2f}", main, now, now, None, m(31, w), [(18, 0, None)], four))
    rows += [
        ("partner 12 years younger, wages 27320.01", 13000, 13000, 12740, None, m(30, 27320.01), [(18, 0, None)], four),
        ("partner 12 years younger, wages 30000, child nine", 9250.80, 9250.80, 7871.55, None, m(30, 30000), [(18, 0, None)], nine),
        ("grown child 13 years younger, wages 30000, child nine", 9250.80, 9713.17, 9713.17, None, m(31, 30000), [(18, 0, None)], nine),
        ("partner 12 years older, wages 30000, child nine", 9250.80, 9250.80, 7871.55, None, m(30, 30000), [(42, 0, None)], nine),
        ("grandmother 13 years older, wages 30000, child nine", 9250.80, 9713.17, 9713.17, None, m(30, 30000), [(43, 0, None)], nine),
        ("dependent 25 years younger, not related, wages 30000", 9250.80, 9250.80, 7871.55, None, m(45, 30000), [(20, 0, "unrelated")], nine),
        ("dependent 25 years younger, parent elsewhere, wages 30000", 9250.80, 9250.80, 7871.55, None, m(45, 30000), [(20, 0, "elsewhere")], nine),
        ("adopted child 12 years younger, own id, wages 30000", 9250.80, 9713.17, 9713.17, None, m(30, 30000), [(18, 0, "mother")], nine),
        ("grown child 13 years younger, wages 19000, June", 792.57, 792.57, 792.57, 6, m(31, 19000), [(18, 0, None)], nine),
        ("grown child 13 years younger, wages 19000, July", 792.57, 1023.75, 1023.75, 7, m(31, 19000), [(18, 0, None)], nine),
        ("partner 12 years younger, wages 19000, June", 792.57, 792.57, 792.57, 6, m(30, 19000), [(18, 0, None)], nine),
        ("partner 12 years younger, wages 19000, July", 792.57, 792.57, 1023.75, 7, m(30, 19000), [(18, 0, None)], nine),
        ("two parents and an uncle without income, wages 40000", 9250.80, 9250.80, 7171.01, None, [(40, 25000, 40), (38, 15000, 40)], [(35, 0, None)], nine),
        ("mother 45, grown child 20 and partner 44, wages 40000", 9250.80, 9250.80, 7171.01, None, m(45, 40000), [(20, 0, None), (44, 0, None)], nine),
        ("partner 28 with 11704 of social security, wages 26000", 12740, 12740, 12740, None, m(30, 26000), [(28, 11704, None)], four),
        ("mother alone, wages 19000, child nine", 9510.80, 9973.17, 9973.17, None, m(30, 19000), [], nine),
    ]
    return [dict(name=n, main=a, now=b, law=c, month=mo, filers=f, others=o, kids=k) for n, a, b, c, mo, f, o, k in rows]


def situation(homes):
    s = {k: {} for k in ("people", "tax_units", "spm_units", "families", "marital_units", "households")}
    blank = dict(employment_income=0, weekly_hours_worked_before_lsr=0, social_security=0, parent_1_id=0, parent_2_id=0, pre_subsidy_childcare_expenses=0,
                 is_unmarried_partner_of_household_head=False, is_related_to_head_or_spouse=True, is_disabled=False)
    for i, h in enumerate(homes, 1):
        b, people = 20 * i, {}
        for j, (age, w, hours) in enumerate(h["filers"]):
            people[f"p{i}_{j}"] = dict(age=age, employment_income=w, weekly_hours_worked_before_lsr=hours, person_id=b + 1 + j, is_tax_unit_head=j == 0, is_tax_unit_spouse=j == 1, is_tax_unit_dependent=False)
        for j, (age, ss, entry) in enumerate(h["others"]):
            q = dict(age=age, social_security=ss, person_id=b + 3 + j, is_tax_unit_head=False, is_tax_unit_spouse=False, is_tax_unit_dependent=True)
            q.update({"partner": dict(is_unmarried_partner_of_household_head=True), "unrelated": dict(is_related_to_head_or_spouse=False),
                      "elsewhere": dict(parent_1_id=b + 18), "mother": dict(parent_1_id=b + 1), None: {}}[entry])
            people[f"d{i}_{j}"] = q
        for j, (age, bill, disabled) in enumerate(h["kids"]):
            people[f"k{i}_{j}"] = dict(age=age, person_id=b + 6 + j, parent_1_id=b + 1, parent_2_id=b + (2 if len(h["filers"]) == 2 else 19), pre_subsidy_childcare_expenses=bill * 52, is_disabled=disabled,
                                       is_tax_unit_head=False, is_tax_unit_spouse=False, is_tax_unit_dependent=True)
        for name, q in people.items():
            s["people"][name] = {k: {2026: v} for k, v in {**blank, **q}.items()}
        couple = [n for n in people if n[0] == "p"]
        s["marital_units"][f"u{i}"] = {"members": couple}
        for name in people:
            if name not in couple:
                s["marital_units"][f"u{name}"] = {"members": [name]}
        for group in ("tax_units", "spm_units", "families"):
            s[group][f"{group[0]}{i}"] = {"members": list(people)}
        s["households"][f"h{i}"] = {"members": list(people), "state_code": {2026: "NH"}}
    return s
