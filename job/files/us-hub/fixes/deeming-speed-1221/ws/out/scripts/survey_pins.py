"""What Colorado's and Virginia's branches would save by fixing each other's branch variable.

Each branch is read only for people tied to its own state. This patches get_override_branch in
memory, so inside one state's branch the other's variable is false, and changes no file.
"""
import sys, time
sys.path.insert(0, "/w/us-hub/fixes/deeming-speed-1221/ws/out/scripts")
import numpy as np
import lib
import measure_cases as cases
from policyengine_us import Simulation
from policyengine_us.tools import period_branch
KINDS = {
    "va_medicaid_parent_coverage": "va_medicaid_parent_eligible",
    "co_adult_financial_medicaid": "co_adult_financial_medicaid_enrolled",
}
VALUES = ["household_benefits", "household_net_income", "medicaid", "ssi", "is_medicaid_eligible", "medicaid_category",
          "co_oap", "co_state_supplement", "snap"]
original = period_branch.get_override_branch


def pinned(simulation, name, period, inputs, *args, **kwargs):
    kind = next((k for k in KINDS if k in name[len(simulation.branch_name):]), None)
    if kind is not None:
        inputs = dict(inputs)
        for other, variable in KINDS.items():
            if other != kind and not period_branch._is_known(simulation, variable, period.this_year):
                inputs[variable] = np.zeros(simulation.get_variable_population(variable).count, dtype=bool)
    return original(simulation, name, period, inputs, *args, **kwargs)


formulas = [f for v in KINDS.values() for f in lib.system().variables[v].formulas.values()]
sit = cases.MEASURED["CO+VA"]()
result = []
for function in (pinned, original):
    for formula in formulas:
        assert "get_override_branch" in formula.__globals__
        formula.__globals__["get_override_branch"] = function
    start = time.time()
    c = lib.count(sit)
    print("== CO+VA", "pinned" if function is pinned else "as is", sum(c.calls.values()), "calls",
          sum(c.branches.values()), "branches", f"{time.time()-start:.1f}s", flush=True)
    sim = Simulation(tax_benefit_system=lib.system(), situation=sit)
    result.append({v: np.array(sim.calculate(v, lib.YEAR)) for v in VALUES})
print("different:", [v for v in VALUES if result[0][v].tobytes() != result[1][v].tobytes()], flush=True)
print("PINS DONE", flush=True)
