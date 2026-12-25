"""Emergency Medicaid before and after the change, household by household, then the changed test file on main's formula."""
import os, sys

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from policyengine_core.reforms import Reform
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem, Simulation

from main_formula import is_emergency_medicaid_eligible as MainFormula


class main_formula_reform(Reform):
    def apply(self):
        self.update_variable(MainFormula)


BASE = {"age": 30, "immigration_status": "UNDOCUMENTED", "receives_medicaid": True, "has_emergency_medical_condition": True}
HOURS = "medicaid_community_engagement_activity_hours"
INCOME = "medicaid_household_income"
HOLD = {"is_medicaid_work_requirement_in_effect": False}
ROWS = [
    ("CA", 2026, {}), ("CA", 2027, {}), ("CA", 2027, HOLD), ("OR", 2027, {}), ("OR", 2027, HOLD), ("DC", 2027, {}),
    ("CA", 2028, {}), ("CA", 2028, {"immigration_status": "DACA"}), ("CA", 2028, {"immigration_status": "TPS"}),
    ("CA", 2028, {"has_emergency_medical_condition": False}), ("CA", 2028, {"immigration_status": "CITIZEN"}),
    ("CA", 2028, {HOURS: 79}), ("CA", 2028, {HOURS: 80}), ("CA", 2028, {HOURS: 81}),
    ("CA", 2028, {INCOME: 6_959.99}), ("CA", 2028, {INCOME: 6_960}), ("CA", 2028, {INCOME: 6_960.01}),
    ("OR", 2028, {}), ("OR", 2028, {HOURS: 80}), ("DC", 2028, {}), ("NY", 2028, {}), ("NV", 2028, {}),
    ("CA", 2028, {"age": 65}), ("CA", 2028, {"age": 18}),
]
print("state year change | full coverage | lost to work rule | emergency on main | emergency now")
for state, year, extra in ROWS:
    person = {k: {year: v} for k, v in {**BASE, **extra}.items()}
    situation = {
        "people": {"p": person},
        "tax_units": {"t": {"members": ["p"]}},
        "spm_units": {"s": {"members": ["p"]}},
        "marital_units": {"m": {"members": ["p"]}},
        "families": {"f": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "state_code": {year: state}}},
    }
    now = Simulation(situation=situation)
    old = Simulation(situation=situation, reform=main_formula_reform)
    show = lambda sim, name: "yes" if bool(sim.calculate(name, year)[0]) else "no"
    print("ROW", state, year, extra, "|", show(now, "is_medicaid_eligible"), "|", show(now, "is_medicaid_ineligible_due_to_work_requirement"),
          "|", show(old, "is_emergency_medicaid_eligible"), "|", show(now, "is_emergency_medicaid_eligible"), flush=True)

system = CountryTaxBenefitSystem()
system.update_variable(MainFormula)
path = "policyengine_us/tests/policy/baseline/gov/hhs/medicaid/emergency_medicaid/is_emergency_medicaid_eligible.yaml"
print("The changed test file on main's formula (failures expected):", flush=True)
print("test runner's code", run_tests(system, [os.path.join(here, "repo", path)], {"verbose": False}))
