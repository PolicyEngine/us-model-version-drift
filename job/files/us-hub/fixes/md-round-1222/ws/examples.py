# The outside reviewer's three examples, on this commit.
import sys
sys.path.insert(0, "/w/us-hub/fixes/md-round-1222/ws/repo")
from policyengine_us import Simulation
def couple(cap, wages, interest, dividends, pension):
    return Simulation(situation={"people": {"a": {"age": {2025: 65}, "employment_income": {2025: wages}, "long_term_capital_gains": {2025: cap}, "taxable_interest_income": {2025: interest}, "non_qualified_dividend_income": {2025: dividends}, "taxable_private_pension_income": {2025: pension}}, "b": {"age": {2025: 60}}},
        "tax_units": {"t": {"members": ["a", "b"], "filing_status": {2025: "JOINT"}}}, "households": {"h": {"members": ["a", "b"], "state_code": {2025: "MD"}}}})
def show(name, sim, right):
    get = lambda v: sim.calculate(v, 2025)
    print(name, "| gross", repr(float(get("irs_gross_income").sum())), "| federal", bool(get("tax_unit_is_required_to_file")[0]), "| Maryland", bool(get("md_must_file")[0]), "| right:", right, "| state tax before credits", float(get("md_income_tax_before_credits")[0]), flush=True)
show("$33,100.01", couple(0, 32957.63, 45.33, 55.15, 41.90), True)
show("$33,100.00", couple(31.85, 32942.17, 68.67, 4.21, 53.10), False)
show("dependent, $8,250.03", Simulation(situation={"people": {"a": {"age": {2025: 20}, "claimed_as_dependent_on_another_return": {2025: True}, "employment_income": {2025: 7800.03}, "taxable_interest_income": {2025: 450}}}, "tax_units": {"t": {"members": ["a"], "filing_status": {2025: "SINGLE"}}}, "households": {"h": {"members": ["a"], "state_code": {2025: "MD"}}}}), False)
show("couple, $1,350 unearned", Simulation(situation={"people": {"a": {"age": {2025: 40}, "employment_income": {2025: 25000}}, "b": {"age": {2025: 65}, "claimed_as_dependent_on_another_return": {2025: True}, "taxable_interest_income": {2025: 1060.55}, "rental_income": {2025: 85.30}, "non_qualified_dividend_income": {2025: 204.15}}}, "tax_units": {"t": {"members": ["a", "b"], "filing_status": {2025: "JOINT"}}}, "households": {"h": {"members": ["a", "b"], "state_code": {2025: "MD"}}}}), False)
