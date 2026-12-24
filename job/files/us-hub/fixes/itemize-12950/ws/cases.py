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


no_tips = [d for d in OTHER if d != "tip_income_deduction"]
tips = [dict(age=45, employment_income=60_000, tip_income=t, treasury_tipped_occupation_code=102) for t in (0, 16_099, 16_100, 16_100.01, 16_101, 24_999, 25_000, 25_001)]
run("Tips only for itemizers", 2026, tips, itemizing=FIVE, other=no_tips)
run("Tips only for itemizers, no branching", 2026, tips, itemizing=FIVE, other=no_tips, branch=False)

iowa = dict(age=45, long_term_capital_gains=45_000, state="IA")
only_charity, only_medical, only_interest = (FIVE + [d] for d in ("charitable_deduction", "medical_expense_deduction", "interest_deduction"))
run("Only charity kept", 2026, [{**iowa, "deductible_mortgage_interest": 20_000, "charitable_cash_donations": g} for g in (0, 225, 226, 1_000, 17_325, 17_326, 25_000)], itemizing=only_charity)
run("Only medical kept", 2026, [{**iowa, "deductible_mortgage_interest": 20_000, "other_medical_expenses": m} for m in (0, 3_375, 5_000, 25_000)], itemizing=only_medical)
run("Only mortgage interest kept", 2026, [{**iowa, "deductible_mortgage_interest": m} for m in (0, 16_099, 16_100, 16_100.01, 16_101, 20_000)], itemizing=only_interest)

rich = dict(age=45, employment_income=100_000, charitable_cash_donations=25_000, deductible_mortgage_interest=30_000, other_medical_expenses=40_000)
run("Texas, only charity", 2026, [rich], itemizing=only_charity)
run("Texas, only interest", 2026, [rich], itemizing=only_interest)
run("Texas, only medical", 2026, [rich], itemizing=only_medical)
run("Texas, all but state and local taxes", 2026, [rich], itemizing=FIVE + ["itemized_deductions_less_salt"])
run("Texas, interest on both lists", 2026, [rich], itemizing=only_interest, other=OTHER + ["interest_deduction"])

seniors = [dict(age=a, taxable_private_pension_income=y, deductible_mortgage_interest=m, state=s) for a in (60, 70) for s, y, m in (("MD", 50_000, 32_000), ("MD", 100_000, 60_000), ("TX", 60_000, 0), ("IA", 30_000, 20_000))]
later = [d for d in OTHER if d not in ("additional_senior_deduction", "auto_loan_interest_deduction")]
run("Repeal that keeps the two expired deductions", 2029, seniors, itemizing=FIVE, other=later)
run("The same with no basic standard deduction", 2029, seniors, itemizing=FIVE, other=later, single=0)
run("Repeal without the expired deductions", 2029, seniors, itemizing=FIVE[:3], other=later)

early = [d for d in OTHER if d != "charitable_deduction_for_non_itemizers"]
run("Only charity kept", 2020, [dict(age=45, employment_income=y, charitable_cash_donations=g, state=s) for y, g, s in ((60_000, 0, "TX"), (60_000, 300, "TX"), (60_000, 12_700, "TX"), (60_000, 12_701, "TX"), (60_000, 20_000, "TX"), (12_000, 300, "IA"), (60_000, 12_000, "MD"))], itemizing=only_charity, other=early)
