"""The description's other rows, and 400 low-income parents with a separate California return."""
import random
from homes import home, law
U, S = {"ca_separate_return": "PARTNER_METHOD_UNKNOWN"}, {"ca_separate_return": "PARTNER_TAKES_STANDARD"}
APART = {"eitc_spouses_lived_apart_last_six_months": True}


def rows():
    out = []
    def one(name, lawful, people, federal="SINGLE", tu=None, new=None, y=2025, read="ca_income_tax"): out.append(home("fixed", y, federal, people, lawful, tu, new, read, name))
    child = dict(employment_income=0, taxable_interest_income=100000, claimed_as_dependent_on_another_return=True, is_tax_unit_head=True)
    one("child of 16 files, 100,000 of interest, 1,000 of investment interest", 6317.50, [dict(age=16, investment_interest_expense=1000, **child)])
    one("the same without investment interest", 6317.50, [dict(age=16, **child)])
    one("full-time student of 20, claimed, the same entries", 6317.50, [dict(age=20, is_full_time_student=True, investment_interest_expense=1000, **child)])
    one("head of household without a child, 100,000, investment_income_form_4952 of 50,000", 2631.29, [dict(age=40, employment_income=100000)], "HEAD_OF_HOUSEHOLD", {"filing_status": "HEAD_OF_HOUSEHOLD", "investment_income_form_4952": 50000})
    interest = dict(age=40, employment_income=100000, investment_interest_expense=50000)
    one("single 100,000, partner standard, 50,000 of interest on Schedule E, entered", 6018.90, [interest], new={**S, "ca_schedule_e_investment_interest_adjustment": 50000})
    one("the same, not entered", 6018.90, [interest], new=S)
    one("the same, interest from Schedule A", 5054.98, [interest], new=S)
    kids = [dict(age=5, child=True), dict(age=8, child=True)]
    one("care credit, head of household 99,000, two children, 6,000 of costs, blank", 408, [dict(age=40, employment_income=99000), *kids], "HEAD_OF_HOUSEHOLD", {"tax_unit_childcare_expenses": 6000}, read="ca_cdcc")
    one("care credit, the same, separate, partners together", 0, [dict(age=40, employment_income=99000), *kids], "HEAD_OF_HOUSEHOLD", {"tax_unit_childcare_expenses": 6000}, U, read="ca_cdcc")
    couple = [dict(age=40, employment_income=0), dict(age=40, employment_income=0, spouse=True)]
    loss = lambda a: dict(age=3, child=True, short_term_capital_gains=-a)
    one("young child credit 2026, couple without income, child's own loss of 39,000, blank", 1229.16, [*couple, loss(39000)], "JOINT", y=2026, read="ca_yctc")
    one("the same with an adjustment of -1,500", 1229.16, [*couple, loss(39000)], "JOINT", new={"ca_federal_agi_adjustment": -1500}, y=2026, read="ca_yctc")
    for a, l in ((38640, 1189), (38641, 1189)): one(f"young child credit, parent without income, child's own loss of {a}", l, [dict(age=40, employment_income=0), loss(a)], "HEAD_OF_HOUSEHOLD", read="ca_yctc")
    for a, l in ((35640, 1189), (35640.01, 0), (35641, 0)): one(f"young child credit, separate, apart, own loss of {a}", l, [dict(age=40, employment_income=0, short_term_capital_gains=-a), dict(age=3, child=True)], "HEAD_OF_HOUSEHOLD", APART, U, read="ca_yctc")
    for a, l in ((479188, 479188), (479189, 479189.25)): one(f"minimum taxable income, separate, {a}", l, [dict(age=40, employment_income=a)], new=S, read="ca_amti")
    for a in (5706, 5706.01): one(f"deduction, separate, unknown, property tax of {a}", a, [dict(age=40, employment_income=90000, real_estate_taxes=a)], new=U, read="ca_deductions")
    r = random.Random(1228)
    for i in range(400):
        y = 2025 + i % 2; ages = sorted(r.randrange(0, 13) for _ in range(r.choice((1, 1, 2, 3)))); w = r.choice((0, r.randrange(1000, 34000, 50), r.randrange(1000, 34000, 50), r.randrange(1000, 34000, 50)))
        apart, said = r.random() < 0.5, r.random() < 0.67; truth = r.choice("IS"); rent = r.choice((0, 12000))
        out.append(home("parents, " + ("apart, " if apart else "together, ") + ("entered" if said else "not entered"), y, "HEAD_OF_HOUSEHOLD", [dict(age=max(ages) + 24, employment_income=w, rent=rent)] + [dict(age=a, child=True) for a in ages],
                        law("SEPARATE", y, w, ages, 0, 0, rent, truth, 0, apart, 120 if rent else None), {"eitc_spouses_lived_apart_last_six_months": apart} if said else {}, {"ca_separate_return": {"I": "PARTNER_ITEMIZES", "S": "PARTNER_TAKES_STANDARD"}[truth]}))
    return out
