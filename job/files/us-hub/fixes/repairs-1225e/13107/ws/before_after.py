"""Emergency Medicaid before and after the change, household by household, then the changed test file on main's formula."""
import os

from main_formula import is_emergency_medicaid_eligible as MainFormula
from policyengine_core.reforms import Reform
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem, Simulation


class main_formula_reform(Reform):
    def apply(self):
        self.update_variable(MainFormula)


STATUS, CONDITION = "immigration_status", "has_emergency_medical_condition"
HOURS = "medicaid_community_engagement_activity_hours"
INCOME = "medicaid_household_income"
HOLD = "is_medicaid_work_requirement_in_effect"
BASE = {"age": 30, STATUS: "UNDOCUMENTED", "receives_medicaid": True, CONDITION: True, HOURS: 0}
# Households in one group run together, and each group gives every household the same list of inputs.
GROUPS = [
    (2026, {}, [("CA", {}), ("OR", {}), ("DC", {})]),
    (2027, {}, [("CA", {}), ("OR", {}), ("DC", {}), ("DC", {HOURS: 80}), ("DC", {"age": 20}), ("DC", {"age": 20, HOURS: 80})]),
    (2027, {HOLD: False}, [("CA", {}), ("OR", {}), ("DC", {})]),
    (2028, {}, [
        ("CA", {}), ("CA", {STATUS: "DACA"}), ("CA", {STATUS: "TPS"}), ("CA", {CONDITION: False}), ("CA", {STATUS: "CITIZEN"}),
        ("CA", {HOURS: 79}), ("CA", {HOURS: 80}), ("CA", {HOURS: 81}), ("CA", {"age": 18}), ("CA", {"age": 65}),
        ("OR", {}), ("OR", {HOURS: 80}), ("NY", {}), ("NV", {}),
        ("DC", {}), ("DC", {HOURS: 80}), ("DC", {"age": 20}), ("DC", {"age": 20, HOURS: 80}), ("DC", {"age": 21, HOURS: 80}),
    ]),
    (2028, {INCOME: 0}, [("CA", {INCOME: 6_959.99}), ("CA", {INCOME: 6_960}), ("CA", {INCOME: 6_960.01})]),
]
NAMES = ["is_medicaid_eligible", "is_medicaid_ineligible_due_to_work_requirement", "is_emergency_medicaid_eligible"]


def table():
    print("ROW year state change | full coverage | lost to the work rule | emergency on main | emergency now")
    for year, extra, rows in GROUPS:
        ids = [f"p{n}" for n in range(len(rows))]
        units = lambda prefix: {f"{prefix}{i}": {"members": [i]} for i in ids}
        situation = {
            "people": {i: {k: {year: v} for k, v in {**BASE, **extra, **change}.items()} for i, (_, change) in zip(ids, rows)},
            "tax_units": units("t"), "spm_units": units("s"), "marital_units": units("m"), "families": units("f"),
            "households": {f"h{i}": {"members": [i], "state_code": {year: state}} for i, (state, _) in zip(ids, rows)},
        }
        now = Simulation(situation=situation)
        full, lost, emergency = [now.calculate(name, year) for name in NAMES]
        before = Simulation(situation=situation, reform=main_formula_reform).calculate(NAMES[2], year)
        for n, (state, change) in enumerate(rows):
            cells = ["yes" if bool(x[n]) else "no" for x in (full, lost, before, emergency)]
            print("ROW", year, state, {**extra, **change}, "|", " | ".join(cells), flush=True)


def tests_on_main_formula(root):
    system = CountryTaxBenefitSystem()
    system.update_variable(MainFormula)
    path = "policyengine_us/tests/policy/baseline/gov/hhs/medicaid/emergency_medicaid/is_emergency_medicaid_eligible.yaml"
    print("The changed test file on main's formula, where failures are expected:", flush=True)
    print("code of that run:", run_tests(system, [os.path.join(root, path)], {"verbose": False}), flush=True)
