"""Calculate each converted formula's own test case, plain and read-only, and
save the result and every array its simulation stored.

TREE is the folder that holds policyengine_us and OUT the .npz file to write.
The cases are the FORMULAS table of the new test file.
"""

import os
import sys

W = "/w/us-hub/fixes/branch-release-1221/ws"
TREE = os.environ["TREE"]
sys.path[:] = [TREE] + [p for p in sys.path if p != f"{W}/repo"]

import numpy as np
import policyengine_us
import policyengine_us.tools.period_branch as module
from policyengine_core.reforms import Reform
from policyengine_us import Simulation

assert policyengine_us.__file__.startswith(TREE), policyengine_us.__file__
for name in ("release_branch", "released", "temporary_override_branch", "discarded_on_error"):
    if not hasattr(module, name):
        setattr(module, name, None)
space = {"__name__": "cases"}
path = f"{W}/repo/policyengine_us/tests/core/test_released_temporary_branches.py"
exec(compile(open(path).read(), path, "exec"), space)

saved = {}
for formula, (situation, variable, when, _, changes) in space["FORMULAS"].items():
    for read_only in (False, True):
        reform = Reform.from_dict(changes, country_id="us") if changes else None
        simulation = Simulation(situation=situation, reform=reform)
        if read_only:
            simulation.make_read_only()
        case = f"{formula}{' read-only' if read_only else ''}"
        value = np.asarray(simulation.calculate(variable, when))
        saved[f"asked|{case}|{variable}"] = value.copy()
        for population in simulation.populations.values():
            for name, holder in population._holders.items():
                for key, array in holder._memory_storage._arrays.items():
                    array = np.asarray(array)
                    if array.dtype.kind == "O":
                        array = array.astype(str)
                    saved[f"stored|{case}|{name}|{key}"] = array.copy()
        print(case, variable, value, len(saved), flush=True)
os.makedirs(os.environ["OUT"], exist_ok=True)
np.savez(f"{os.environ['OUT']}/formulas.npz", **saved)
