"""Rates and net income of two made-up homes, as a chart and as a report's own list ask for them, with the code checked out now."""
import json, sys
from uuid import UUID
from policyengine_simulation_contract.household_execution import HouseholdExecutionRequest, HouseholdWorkerIdentity
from policyengine_simulation_executor.household_calculation import HouseholdCalculationDependencies, calculate_household, installed_household_bundle

RESPONSES = {"gov.simulation.labor_supply_responses.elasticities.income.all": {"2026-01-01.2100-12-31": -0.05},
             "gov.simulation.labor_supply_responses.elasticities.substitution.all": {"2026-01-01.2100-12-31": 0.25},
             "gov.irs.income.bracket.rates.2": {"2026-01-01.2100-12-31": 0.2}}
CUT = {"gov.irs.income.bracket.rates.2": {"2026-01-01.2100-12-31": 0.2}}

def home(state, pay, children):
    you = {"age": {"2026": 40}, "employment_income": {"2026": pay}}
    people = {"you": you, **{f"child {i}": {"age": {"2026": a}, "is_tax_unit_dependent": {"2026": True}} for i, a in enumerate(children, 1)}}
    one = {"your unit": {"members": list(people)}}
    return {"people": people, "tax_units": one, "spm_units": one, "families": one,
            "marital_units": {"your marital unit": {"members": ["you"]}, **{f"unit {n}": {"members": [n]} for n in people if n != "you"}},
            "households": {"your household": {"members": list(people), "state_name": {"2026": state}}}}

def ask(state, pay, children, variables, parameters, axes=None):
    household = home(state, pay, children)
    if axes:
        household["axes"] = axes
    request = HouseholdExecutionRequest.model_validate({"calculation_id": UUID(int=7), "country": "us", "year": "2026", "household": household, "policy": {"parameters": parameters},
        "variables": variables, "bundle": installed_household_bundle("us").model_dump(mode="json")})
    outcome = calculate_household(request, worker=HouseholdWorkerIdentity(application_name="policyengine-simulation-v2-d2-7", function_name="calculate_household_us"), dependencies=HouseholdCalculationDependencies())
    if not hasattr(outcome, "output"):
        return str(outcome)[:600]
    s = outcome.output.household.to_situation(); found = {}
    for group in ("households", "people"):
        for key, entity in s[group].items():
            if group == "people" and key != "you":
                continue
            found.update({n: v["2026"] for n, v in entity.items() if n in variables and isinstance(v, dict)})
    return found

rows = {}
chart = ["household_net_income", "marginal_tax_rate", "employment_income"]
axes = [[{"name": "employment_income", "count": 9, "min": 0, "max": 80000, "period": "2026"}]]
full = [[{"name": "employment_income", "count": 9, "min": 0, "max": 80000, "period": "2026"}]]
for state in ("IA", "NY", "OH", "TX", "CA"):
    for children in ((7,), (4, 9)):
        name = f"{state}, {len(children)} children"
        rows[f"{name}: chart across earnings"] = ask(state, 30000, children, chart, {}, axes)
        rows[f"{name}: own earnings"] = ask(state, 30000, children, ["employment_income", "marginal_tax_rate"], {})
json.dump(rows, open(sys.argv[1], "w"), indent=1)
for name, row in rows.items():
    print(name, row)
