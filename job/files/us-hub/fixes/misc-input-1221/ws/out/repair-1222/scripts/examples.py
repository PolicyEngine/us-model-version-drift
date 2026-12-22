"""Worked examples: what a filer sees when they enter fees."""
import numpy as np

from policyengine_us import Simulation

NEW = "other_limited_miscellaneous_deductions"


def show(label, state, year, people, outputs, household=None, tax_unit=None):
    names = [f"p{i}" for i in range(len(people))]
    sim = Simulation(
        situation={
            "people": {n: {k: {year: v} for k, v in p.items()} for n, p in zip(names, people)},
            "tax_units": {"t": {"members": names, **{k: {year: v} for k, v in (tax_unit or {}).items()}}},
            "households": {"h": {"members": names, "state_code": {year: state}, **{k: {year: v} for k, v in (household or {}).items()}}},
        }
    )
    values = {o: [round(float(x), 2) for x in np.atleast_1d(sim.calculate(o, year))] for o in outputs}
    print(label, values, flush=True)


head = {"age": 40, "is_tax_unit_head": True}
CA = ["ca_misc_deduction", "ca_itemized_deductions", "ca_income_tax", "ca_amti_adjustments", "ca_amt", "income_tax"]
for fee in (0, 5_000):
    show(f"CA 2026 single 100,000 wages, 10,000 property tax, fee {fee}", "CA", 2026,
         [{**head, "employment_income": 100_000, "real_estate_taxes": 10_000, NEW: fee}], CA)
for interest in (0, 4_000):
    for new, inv in ((0, 0), (2_500, 0), (0, 2_500), (2_500, 2_500)):
        show(f"CA 2026 investment interest {interest}: new input {new}, investment_expenses {inv}", "CA", 2026,
             [{**head, "employment_income": 100_000, "real_estate_taxes": 10_000, "investment_interest_expense": interest, NEW: new, "investment_expenses": inv}],
             ["ca_misc_deduction", "ca_investment_interest_expense_deduction", "ca_itemized_deductions", "ca_investment_interest_deduction", "ca_amti_adjustments", "ca_income_tax"])
for fee in (0, 2_800):
    show(f"NYC 2026 single 90,000 wages, 20,000 property tax, fee {fee}", "NY", 2026,
         [{**head, "employment_income": 90_000, "real_estate_taxes": 20_000, NEW: fee}],
         ["ny_misc_deduction", "ny_itemized_deductions", "nyc_taxable_income", "nyc_income_tax", "ny_income_tax", "salt_deduction", "income_tax"], {"in_nyc": True})
for payer in ("parent", "child"):
    parent, child = dict(head, employment_income=50_000), {"age": 16, "is_tax_unit_dependent": True}
    (parent if payer == "parent" else child)[NEW] = 2_500
    show(f"TX 2017 parent 50,000 wages, {payer} pays 2,500", "TX", 2017, [parent, child], ["total_misc_deductions", "misc_deduction"])
for fee in (0, 4_500):
    show(f"MN 2017 single 100,000 wages, 20,000 gifts, fee {fee}", "MN", 2017,
         [{**head, "employment_income": 100_000, "charitable_cash_donations": 20_000, NEW: fee}],
         ["misc_deduction", "mn_itemizing", "mn_amt_taxable_income", "mn_amt", "mn_income_tax"])
for fee in (0, 10_000):
    show(f"AR 2026 couple 54,500 and 45,500 wages, 2,000 employee expenses, fee {fee}", "AR", 2026,
         [{**head, "employment_income": 54_500, "unreimbursed_business_employee_expenses": 2_000},
          {"age": 40, "is_tax_unit_spouse": True, "employment_income": 45_500, NEW: fee}],
         ["ar_agi_indiv", "ar_misc_deduction_indiv", "ar_itemized_deductions_indiv", "ar_income_tax"])
