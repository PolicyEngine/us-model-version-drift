"""Deepest Python stack a calculation reaches, against the interpreter's default limit."""
import os, sys
sys.path.insert(0, "/w/us-hub/fixes/deeming-speed-1221/ws/out/scripts")
print("default recursion limit", sys.getrecursionlimit())
import lib
import measure_cases as cases
from policyengine_core.simulations import Simulation as Core
original = Core._run_formula
deepest = [0, None]


def run_formula(sim, variable, population, period):
    frame, depth = sys._getframe(), 0
    while frame is not None:
        depth += 1
        frame = frame.f_back
    if depth > deepest[0]:
        deepest[:] = [depth, f"{sim.branch_name} {variable.name}"]
    return original(sim, variable, population, period)


Core._run_formula = run_formula
print("limit after import", sys.getrecursionlimit())
for label, states in (("TX", ["TX"]), ("VA", ["VA"]), ("CO+VA", ["CO", "VA"])):
    deepest[:] = [0, None]
    lib.run(cases.build(states))
    print(os.environ.get("LABEL"), label, deepest, flush=True)
