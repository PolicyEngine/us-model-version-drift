"""Which filers itemize, and what they owe, under several reforms of the federal deduction lists."""
import numpy as np
from policyengine_us import Simulation
from policyengine_core.reforms import Reform
from policyengine_core.periods import instant

FIVE = ["qualified_business_income_deduction", "tip_income_deduction", "overtime_income_deduction",
        "additional_senior_deduction", "auto_loan_interest_deduction"]
OTHER = ["charitable_deduction_for_non_itemizers", "standard_deduction", *FIVE]
KEYS = ["age", "employment_income", "taxable_private_pension_income", "long_term_capital_gains", "deductible_mortgage_interest",
        "charitable_cash_donations", "tip_income", "treasury_tipped_occupation_code", "other_medical_expenses"]


def reform(itemizing=None, other=None, single=None, branch=None):
    def modify(parameters):
        lists = parameters.gov.irs.deductions
        start = instant("2015-01-01")
        if itemizing is not None:
            lists.deductions_if_itemizing.update(start=start, value=itemizing)
        if other is not None:
            lists.deductions_if_not_itemizing.update(start=start, value=other)
        if single is not None:
            lists.standard.amount.SINGLE.update(start=start, value=single)
        if branch is not None:
            parameters.gov.simulation.branch_to_determine_itemization.update(start=start, value=branch)
        return parameters

    class changed(Reform):
        def apply(self):
            self.modify_parameters(modify)

    return changed


def run(title, year, cases, **changes):
    people, units, homes = {}, {}, {}
    for number, case in enumerate(cases):
        name = f"p{number}"
        people[name] = {key: {year: case.get(key, 0)} for key in KEYS}
        units[f"t{number}"] = {"members": [name]}
        homes[f"h{number}"] = {"members": [name], "state_code": {year: case.get("state", "TX")}}
    situation = {"people": people, "tax_units": units, "households": homes,
                 "marital_units": {f"m{n}": {"members": [f"p{n}"]} for n in range(len(cases))},
                 "families": {f"f{n}": {"members": [f"p{n}"]} for n in range(len(cases))},
                 "spm_units": {f"s{n}": {"members": [f"p{n}"]} for n in range(len(cases))}}
    sim = Simulation(situation=situation, reform=reform(**changes))
    choice = sim.calculate("tax_unit_itemizes", year)
    columns = {name: sim.calculate(name, year) for name in ("income_tax", "state_income_tax", "taxable_income", "taxable_income_deductions")}
    forced = {}
    for value in (True, False):
        other = Simulation(situation=situation, reform=reform(**changes))
        other.set_input("tax_unit_itemizes", year, np.full(len(cases), value))
        forced[value] = (other.calculate("income_tax", year), other.calculate("state_income_tax", year), other.calculate("taxable_income_deductions", year))
    print(f"\n## {title} ({year})")
    for n, case in enumerate(cases):
        told = ", ".join(f"{k}={v}" for k, v in case.items())
        print(f"{told}\n   itemizes {bool(choice[n])}  " + "  ".join(f"{k} {float(v[n]):,.2f}" for k, v in columns.items()))
        print("   made to itemize: " + " / ".join(f"{float(v[n]):,.2f}" for v in forced[True]) + "   made not to: " + " / ".join(f"{float(v[n]):,.2f}" for v in forced[False]))


only_charity = FIVE + ["charitable_deduction"]
maryland = dict(age=60, taxable_private_pension_income=50_000, deductible_mortgage_interest=32_000, state="MD")
texas = dict(age=50, taxable_private_pension_income=200_000, long_term_capital_gains=2_000_000, charitable_cash_donations=500_000)
colorado = dict(age=45, employment_income=60_000, state="CO")
run("Only charity kept", 2026, [maryland, {**maryland, "charitable_cash_donations": 5_000}, texas, colorado, {**colorado, "charitable_cash_donations": 5_000}], itemizing=only_charity)
later = [d for d in OTHER if d not in ("additional_senior_deduction", "auto_loan_interest_deduction")]
retired = [dict(age=a, taxable_private_pension_income=50_000, deductible_mortgage_interest=m, state="MD") for a in (64, 65, 70) for m in (0, 20_000, 32_000, 60_000)]
run("Repeal that keeps the two expired deductions", 2029, retired, itemizing=FIVE, other=later)
run("The same without branching", 2029, retired, itemizing=FIVE, other=later, branch=False)
