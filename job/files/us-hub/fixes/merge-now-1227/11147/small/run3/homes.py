"""Made-up California homes for 2025 and 2026, ordinary ones first, with the lawful tax of each (hand.py). Imports no model code."""
import random
from hand import law
LONG = dict(S="SINGLE", M="SEPARATE", H="HEAD_OF_HOUSEHOLD", J="JOINT")
APART = "eitc_spouses_lived_apart_last_six_months"
METHOD = dict(I="PARTNER_ITEMIZES", S="PARTNER_TAKES_STANDARD", U="PARTNER_METHOD_UNKNOWN")


def homes(seed=1228261147):
    r = random.Random(seed); out = []
    def pay(low=False):
        u = r.random()
        if low: return 0 if u < 0.2 else r.randrange(1000, 34000, 50)
        return 0 if u < 0.06 else r.randrange(1000, 36000, 50) if u < 0.38 else r.randrange(36000, 100000, 100) if u < 0.76 else r.randrange(100000, 250000, 100)
    def add(kind, y, federal, people, lawful, tu=None, new=None, note="", other=None):
        out.append(dict(id=len(out), kind=kind, year=y, federal=LONG[federal], people=people, law=lawful, tu=tu or {}, new=new or {}, note=note, other=other))
    def family(age, wages, ages, rent=0, tax=0, spouse=None, **more):
        return [dict(age=age, employment_income=wages, rent=rent, real_estate_taxes=tax, **more)] + ([dict(age=age, employment_income=spouse, spouse=True)] if spouse is not None else []) + [dict(age=a, child=True) for a in ages]
    for y in (2025, 2026):
        for i in range(360):   # ordinary homes without a new entry; the last 40 have more than $250,000
            high = i >= 320; s = r.choice("SSSJJJHHH" if not high else "SJJH")
            ages = sorted(r.randrange(0, 18) for _ in range(0 if s == "S" else r.choice((0, 1, 2, 3)) if s == "J" else r.choice((1, 1, 2, 3))))
            age = max(ages) + r.randrange(20, 34) if ages else r.randrange(26, 82)
            wages = r.randrange(250000, 1000001, 100) if high else pay(); second = (0 if high or r.random() < 0.4 else pay() // 2) if s == "J" else None
            owner = r.random() < 0.45; tax = r.randrange(0, 40001 if high else 18001, 250) if owner else 0; two = 2 if s in "JH" else 1
            add("higher income" if high else "ordinary", y, s, family(age, wages, ages, 0 if owner else 12000, tax, second),
                law(y, s, wages + (second or 0), ages, (age >= 65) * (2 if s == "J" else 1), tax, 0 if owner else 60 * two))
        for i in range(100):   # a separate California return
            f = r.choice("SSSHHHM"); ages = sorted(r.randrange(0, 18) for _ in range(0 if f == "S" else r.choice((1, 1, 2)) if f == "H" else r.choice((0, 1, 2))))
            age = max(ages) + r.randrange(20, 34) if ages else r.randrange(26, 64); wages = r.randrange(250000, 700001, 100) if r.random() < 0.12 else pay()
            truth, known, apart, says = r.choice("IS"), r.random() < 0.7, r.random() < 0.5, r.random() < 0.5
            owner = r.random() < 0.5; tax = r.randrange(0, 18001, 250) if owner else 0; renter = 0 if owner else 60 if f in "SM" else 120
            adjust = r.choice((1500, -1500)) if wages > 60000 and r.random() < 0.15 else 0
            tu = {APART: apart} if says else {}
            if f == "M": tu["filing_status"] = "SEPARATE"
            add("separate, partner's method " + ("known" if known else "unknown"), y, f, family(age, wages, ages, 0 if owner else 12000, tax),
                law(y, "M", wages, ages, 0, tax, renter, truth, adjust, apart), tu, {"ca_separate_return": METHOD[truth if known else "U"], **({"ca_federal_agi_adjustment": adjust} if adjust else {})},
                f"{'apart' if apart else 'together'}, {'entered' if says else 'blank'}, partner {truth}")
        for i in range(260):   # parents with little income and a separate California return: lived together or apart, entered or blank
            ages = sorted(r.randrange(0, 13) for _ in range(r.choice((1, 1, 2, 3)))); wages = pay(low=True); truth = r.choice("IS"); renter = r.choice((0, 120))
            apart, says = r.random() < 0.5, r.random() < 0.5
            note = f"{'apart' if apart else 'together'}, {'entered' if says else 'blank'}"
            add("low-income parent, " + note, y, "H", family(max(ages) + r.randrange(20, 32), wages, ages, 100 * renter), law(y, "M", wages, ages, 0, 0, renter, truth, 0, apart),
                {APART: apart} if says else {}, {"ca_separate_return": METHOD[truth]}, note,
                law(y, "M", wages, ages, 0, 0, renter, truth, 0, True))   # other: the tax if the credits stay
        for i in range(30):   # former foster youth with a separate California return, with and without a child
            ages = [r.randrange(0, 3)] if r.random() < 0.7 else []; wages = r.randrange(1000, 27000, 50); apart, says = r.random() < 0.5, r.random() < 0.5
            add("former foster youth" + ("" if ages else " without a child"), y, "H" if ages else "S", family(r.randrange(20, 26), wages, ages, was_in_foster_care=True), law(y, "M", wages, ages, 0, 0, 0, None, 0, apart, 1),
                {APART: apart} if says else {}, {"ca_separate_return": METHOD["U"]}, f"{'apart' if apart else 'together'}, {'entered' if says else 'blank'}")
        for i in range(40):   # a separate FEDERAL return, half of them without a new entry: must stay as on main
            ages = sorted(r.randrange(0, 13) for _ in range(r.choice((1, 2)))); wages = pay(low=True); apart, says, new = r.random() < 0.5, r.random() < 0.6, i % 2
            add("federal separate return" + (", also entered for California" if new else ""), y, "M", family(max(ages) + r.randrange(20, 32), wages, ages), law(y, "M", wages, ages, apart=apart),
                {"filing_status": "SEPARATE", **({APART: apart} if says else {})}, {"ca_separate_return": METHOD["U"]} if new else {}, f"{'apart' if apart else 'together'}, {'entered' if says else 'blank'}")
    return out


def fixed(start):
    """The rows of the description and the limits, with amounts worked out by hand from the forms: name, amount by law, wages, federal status, children, entries, year, the amount that is read."""
    I, S, U = ({"ca_separate_return": METHOD[x]} for x in "ISU"); NO, YES = {APART: False}, {APART: True}; out = []
    def row(name, lawful, wages, federal="S", ages=(), new=None, tu=None, y=2025, read="ca_income_tax", spouse=False, **facts):
        people = [dict(age=40, employment_income=wages, **facts)] + ([dict(age=40, employment_income=0, spouse=True)] if spouse else []) + [a if isinstance(a, dict) else dict(age=a, child=True) for a in ages]
        out.append(dict(id=start + len(out), kind="fixed", year=y, federal=LONG[federal], people=people, law=lawful, tu=tu or {}, new=new or {}, note=name, other=None, read=read))
    row("head of household, child of 8, 120,000", 3881.06, 120000, "H", (8,)); row("the same, separate", 6439.98, 120000, "H", (8,), U)
    for n, v, l in (("blank", None, 23456.34), ("unknown", U, 23489.35), ("partner takes standard", S, 23807.98)): row(f"single 300,000, 12,000 to charity, {n}", l, 300000, new=v, tu={"ca_charitable_deduction": 12000})
    for n, v, l in (("blank", None, 4124.98), ("partner itemizes", I, 4376.64)): row(f"single 90,000, property tax 3,000, {n}", l, 90000, new=v, real_estate_taxes=3000)
    for n, v, l in (("blank", None, 15272.35), ("partner itemizes", I, 17864.21)): row(f"single 300,000, property tax 100,000, {n}", l, 300000, new=v, real_estate_taxes=100000)
    for w, l in ((53993, 120), (53994, 120), (53994.01, 0), (53995, 0)): row(f"renter's credit, separate head of household, {w}", l, w, "H", (8,), U, read="ca_renter_credit", rent=12000)
    for y, l in ((2025, 2343.84), (2026, 2521.84)):   # 2026: 1,292.41 and 1,229.43
        row(f"parent {y}, 10,000, child of 3, no California entry", -l, 10000, "H", (3,), y=y)
        for n, tu, v in (("together, entered no", NO, 0), ("apart, entered yes", YES, -l), ("apart, blank", {}, -l), ("together, blank", {}, 0)): row(f"the same, separate, {n}", v, 10000, "H", (3,), U, tu, y)
    for a in ("investment_expenses",): row("head of household without a child, 100,000, investment_expenses of 50,000", 2631.29, 100000, "H", tu={"filing_status": LONG["H"]}, **{a: 50000})
    row("the same, investment_income_form_4952 of 50,000", 2631.29, 100000, "H", tu={"filing_status": LONG["H"], "investment_income_form_4952": 50000})
    child = dict(taxable_interest_income=100000, claimed_as_dependent_on_another_return=True, is_tax_unit_head=True)
    for n, more in (("1,000 of investment interest", dict(investment_interest_expense=1000)), ("no investment interest", {})):
        row(f"child of 16 files, 100,000 of interest, {n}", 6317.50, 0, **child, **more); out[-1]["people"][0]["age"] = 16
    interest = dict(investment_interest_expense=50000)
    row("single 100,000, partner takes standard, 50,000 of interest on Schedule E, entered", 6018.90, 100000, new={**S, "ca_schedule_e_investment_interest_adjustment": 50000}, **interest)
    row("the same, not entered", 6018.90, 100000, new=S, **interest)
    kids = (5, 8)
    for w, l in ((99000, 408), (69000, 516)):
        row(f"care credit, head of household {w}, two children, 6,000 of costs, no California entry", l, w, "H", kids, tu={"tax_unit_childcare_expenses": 6000}, read="ca_cdcc"); row("the same, separate, partners lived together", 0, w, "H", kids, U, {"tax_unit_childcare_expenses": 6000, **NO}, read="ca_cdcc")
    loss = lambda a: (dict(age=3, child=True, short_term_capital_gains=-a),)
    row("young child credit 2026, couple without income, child's own loss of 39,000", 1229.43, 0, "J", loss(39000), y=2026, read="ca_yctc", spouse=True)
    row("the same with an adjustment of -1,500", 1229.43, 0, "J", loss(39000), {"ca_federal_agi_adjustment": -1500}, y=2026, read="ca_yctc", spouse=True)
    for a, l in ((35640, 1189), (35640.01, 0)):
        row(f"young child credit, separate, apart, entered yes, own loss of {a}", l, 0, "H", (3,), U, YES, read="ca_yctc", short_term_capital_gains=-a); row("the same, blank", l, 0, "H", (3,), U, read="ca_yctc", short_term_capital_gains=-a)
    for w, a, b in ((252203, 153, 153), (252204, 147, 147), (254000, 147, 141)): row(f"exemption credit 2025, single, {w}", a, w, read="ca_exemptions"); row(f"the same, separate", b, w, new=U, read="ca_exemptions")
    for w, a, b in ((260778, 158, 158), (260779, 152, 152), (262029, 152, 146), (263279, 146, 140)): row(f"exemption credit 2026, single, {w}", a, w, y=2026, read="ca_exemptions"); row(f"the same, separate", b, w, new=U, y=2026, read="ca_exemptions")
    for w, l in ((32900, None), (32901, 0)):   # the income limit of the earned income credit, blank
        row(f"earned income credit 2025, separate, blank, child of 8, {w}", 1.0 if l is None else l, w, "H", (8,), U, read="ca_eitc")
    return out


if __name__ == "__main__":
    for got, want in ((law(2025, "S", 60000), 1639.53), (law(2025, "H", 120000, (8,)), 3881.06), (law(2025, "M", 120000, (8,)), 6439.98), (law(2025, "J", 150000, (8, 10)), 4599.14),
                      (law(2025, "S", 300000, property_tax=100000), 15272.35), (law(2025, "M", 300000, property_tax=100000, partner="I"), 17864.21), (law(2025, "M", 485000, property_tax=200000, partner="I"), 34051.71),
                      (law(2025, "S", 485000, property_tax=200000), 29858.43), (law(2025, "M", 90000, property_tax=3000, partner="I"), 4376.64), (law(2025, "M", 80000, property_tax=20000, partner="S"), 3194.98),
                      (law(2025, "H", 10000, (3,)), -2343.84), (law(2025, "M", 10000, (3,), apart=False), 0), (law(2025, "H", 15000, (3,)), -1727.44)):
        print("ok " if abs(got - want) < 0.011 else "DIFFERS", round(got, 3), want)
    from collections import Counter
    h = homes(); print(len(fixed(len(h))), "fixed"); print(len(h), Counter(x["kind"] for x in h))
