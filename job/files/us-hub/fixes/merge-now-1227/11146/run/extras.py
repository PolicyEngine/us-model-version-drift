"""The kinds that can still end further, one household and one simulation each. Usage: extras.py <main|change>"""
import sys, traceback
from policyengine_us import Simulation

new = sys.argv[1] == "change"
NEW = {"state_and_local_tax_election", "va_conformity_addition", "va_conformity_subtraction"}


def one(label, state, year, people, unit, wanted):
    names = [f"p{i}" for i in range(len(people))]
    unit = {k: {year: v} for k, v in unit.items() if new or k not in NEW}
    situation = {
        "people": {n: {k: {year: v} for k, v in p.items()} for n, p in zip(names, people)},
        "tax_units": {"t": {"members": names, **unit}}, "households": {"h": {"members": names, "state_code": {year: state}}},
        "families": {"f": {"members": names}}, "spm_units": {"s": {"members": names}}, "marital_units": {"m": {"members": names}}}
    try:
        sim = Simulation(situation=situation)
        print("EXTRA", sys.argv[1], label, year, "; ".join(f"{v} {float(sim.calculate(v, year)[0]):,.2f}" for v in wanted), flush=True)
    except Exception:
        print("EXTRA", sys.argv[1], label, "stopped:", traceback.format_exc()[-400:], flush=True)


def person(wages, gifts=0, real=0, medical=0, age=35):
    return {"age": age, "employment_income": wages, "charitable_cash_donations": gifts, "real_estate_taxes": real, "other_medical_expenses": medical}


taxes = lambda i, s, local=0, **k: {"state_withheld_income_tax": i, "local_income_tax": local, "state_and_local_sales_tax": s, **k}
VA, TAX = ["va_itemized_deductions", "state_income_tax", "income_tax"], ["state_income_tax", "income_tax"]
for elect in ("", "INCOME_TAX", "SALES_TAX"):
    e = {"state_and_local_tax_election": elect} if elect else {}
    one(f"VA larger sales tax, election [{elect}]", "VA", 2024, [person(120_000, 24_000, 2_000)], taxes(4_000, 7_000, **e), VA)
    one(f"CO line 5a typed as 6,000 like the sales tax, election [{elect}]", "CO", 2025, [person(140_000, 24_000, 2_000)], taxes(4_500, 6_000, state_and_local_sales_or_income_tax=6_000, **e), ["co_state_addback", *TAX])
    one(f"MO larger sales tax, election [{elect}]", "MO", 2025, [person(120_000, 24_000, 2_000)], taxes(4_000, 7_000, **e), ["mo_net_state_income_taxes", *TAX])
    one(f"MD larger sales tax, election [{elect}]", "MD", 2025, [person(120_000, 24_000, 2_000)], taxes(4_000, 7_000, **e), ["md_itemized_deductions", *TAX])
one("VA couple, conformity subtraction 12,000", "VA", 2025, [person(120_000, 36_000, 2_000), person(15_000, age=34)], taxes(8_000, 6_000, va_conformity_subtraction=12_000), ["va_agi", "va_spouse_tax_adjustment", *VA])
for prior in (None, 0):
    k = {} if prior is None else {"or_tax_before_credits_in_prior_year": prior}
    one(f"OR kicker, prior-year tax [{prior}]", "OR", 2025, [person(176_700, 34_000, 2_000)], taxes(3_433, 5_200, 1_767, state_and_local_tax_election="SALES_TAX", **k), ["or_itemized_deductions", "or_kicker", *TAX])
one("VA federal medical deduction 8,000 beside expenses of 2,000", "VA", 2025, [person(100_000, 19_000, 0, 2_000, 42)], taxes(3_000, 0, medical_expense_deduction=8_000), VA)
one("VA federal medical deduction 8,000 without expenses", "VA", 2025, [person(100_000, 19_000, 0, 0, 42)], taxes(3_000, 0, medical_expense_deduction=8_000), VA)
print("EXTRA", sys.argv[1], "end")
