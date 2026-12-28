"""Rates and net income of two made-up homes, as a chart and as a report's own list ask for them, with the code checked out now."""
import json, sys
from uuid import UUID
from policyengine_simulation_contract.household_execution import HouseholdExecutionRequest, HouseholdWorkerIdentity
from policyengine_simulation_executor.household_calculation import HouseholdCalculationDependencies, calculate_household, installed_household_bundle

RESPONSES = {"gov.simulation.labor_supply_responses.elasticities.income.all": {"2026-01-01.2100-12-31": -0.05},
             "gov.simulation.labor_supply_responses.elasticities.substitution.all": {"2026-01-01.2100-12-31": 0.25},
             "gov.irs.income.bracket.rates.2": {"2026-01-01.2100-12-31": 0.2}}
CUT = {"gov.irs.income.bracket.rates.2": {"2026-01-01.2100-12-31": 0.2}}

def home(state, pay):
    one = {"your unit": {"members": ["you"]}}
    return {"people": {"you": {"age": {"2026": 40}, "employment_income": {"2026": pay}}}, "tax_units": one, "spm_units": one, "families": one, "marital_units": one,
            "households": {"your household": {"members": ["you"], "state_name": {"2026": state}}}}

def ask(state, pay, variables, parameters, axes=None):
    household = home(state, pay)
    if axes:
        household["axes"] = axes
    request = HouseholdExecutionRequest.model_validate({"calculation_id": UUID(int=7), "country": "us", "year": "2026", "household": household, "policy": {"parameters": parameters},
        "variables": variables, "bundle": installed_household_bundle("us").model_dump(mode="json")})
    outcome = calculate_household(request, worker=HouseholdWorkerIdentity(application_name="policyengine-simulation-v2-d2-7", function_name="calculate_household_us"), dependencies=HouseholdCalculationDependencies())
    if not hasattr(outcome, "output"):
        return str(outcome)[:600]
    s = outcome.output.household.to_situation(); found = {}
    for group in ("people", "households", "tax_units"):
        for entity in s[group].values():
            found.update({n: v["2026"] for n, v in entity.items() if n in variables and isinstance(v, dict)})
    return found

rows = {}
for state in ("TX", "IA"):
    own = ["household_net_income", "income_tax", "employment_income"]; chart = ["household_net_income", "marginal_tax_rate", "employment_income"]
    axes = [[{"name": "employment_income", "count": 5, "min": 0, "max": 200000, "period": "2026"}]]
    rows[f"{state} chart across earnings"] = ask(state, 60000, chart, {}, axes)
    rows[f"{state} chart, own earnings"] = ask(state, 60000, ["employment_income", "marginal_tax_rate"], {})
    rows[f"{state} report's own list, current law"] = ask(state, 60000, own, {})
    rows[f"{state} report's own list, lower rate"] = ask(state, 60000, own, CUT)
    rows[f"{state} report's own list, lower rate with labor responses"] = ask(state, 60000, own, RESPONSES)
json.dump(rows, open(sys.argv[1], "w"), indent=1)
for name, row in rows.items():
    print(name, row)
