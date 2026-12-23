"""Where the calculations that remain are, in the random batch of all states: by branch path, and by variable inside the Virginia branches.
Then what Colorado's and Virginia's branches would save on that batch by fixing each other's variable (in memory, no file changed)."""
import collections, os, sys, time
sys.path.insert(0, "/w/us-hub/fixes/deeming-speed-1221/ws/out/scripts")
os.environ.setdefault("LABEL", "new")
import numpy as np
import lib
from perf_cases import MIXED
from policyengine_us import Simulation
from policyengine_us.tools import period_branch
lib.system()


def short(path):
    for old, new in (("_2027", ""), ("medicaid_adult_group_child_coverage", "child coverage"), ("va_medicaid_parent_coverage", "Virginia parent"),
                     ("co_adult_financial_medicaid", "Colorado Adult Financial"), ("_", " ")):
        path = path.replace(old, new)
    return path


for case in ("all states but CO and VA", "all states but CO"):
    start = time.time()
    c = lib.count(MIXED[case]())
    print("==", case, sum(c.calls.values()), "calls", sum(c.branches.values()), "branches", f"{time.time()-start:.0f}s", flush=True)
    for path, n in c.by_path().most_common(25):
        print(f"{n:9d}  {short(path)}")
    inside = collections.Counter()
    for (path, variable), n in c.formulas.items():
        if "va_medicaid_parent_coverage" in path:
            inside[variable] += n
    print("formula runs inside Virginia's branches:", sum(inside.values()), "of", sum(c.formulas.values()))
    groups = collections.Counter()
    for variable, n in inside.items():
        groups[variable.split("_")[0]] += n
    print("by first word of the variable's name:", groups.most_common(40), flush=True)

KINDS = {"va_medicaid_parent_coverage": "va_medicaid_parent_eligible", "co_adult_financial_medicaid": "co_adult_financial_medicaid_enrolled"}
VALUES = ["household_benefits", "household_net_income", "medicaid", "ssi", "is_medicaid_eligible", "medicaid_category", "co_oap", "co_state_supplement", "snap"]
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
sit = MIXED["all states"]()
result = []
for function in (pinned, original):
    for formula in formulas:
        assert "get_override_branch" in formula.__globals__
        formula.__globals__["get_override_branch"] = function
    with lib.Counting() as c:
        sim = Simulation(tax_benefit_system=lib.system(), situation=sit)
        start = time.process_time()
        sim.calculate("household_benefits", lib.YEAR)
        cpu = time.process_time() - start
    print("== all states", "pinned" if function is pinned else "as is", sum(c.calls.values()), "calls", sum(c.branches.values()), "branches", f"{cpu:.0f} s of CPU while counting", flush=True)
    result.append({v: np.array(sim.calculate(v, lib.YEAR)) for v in VALUES})
print("different:", [v for v in VALUES if result[0][v].tobytes() != result[1][v].tobytes()], flush=True)
print("REST DONE", flush=True)
