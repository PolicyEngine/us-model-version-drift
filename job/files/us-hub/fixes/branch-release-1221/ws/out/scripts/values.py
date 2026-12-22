"""Calculate the comparison variables for every case and save every stored value.

TREE is the folder that holds policyengine_us, OUT the folder that gets one
.npz per case, and ONLY an optional comma list of case-name prefixes. A case
that already has its file is skipped, so a stopped run can be started again.
"""

import os
import sys
import time

W = "/w/us-hub/fixes/branch-release-1221/ws"
sys.path[:0] = [f"{W}/out/scripts", os.environ["TREE"]]

import numpy as np
import policyengine_core
import policyengine_us
from situations import CASES, VARIABLES, YEAR
from policyengine_us import Simulation

print("core", policyengine_core.__file__, "us", policyengine_us.__file__, flush=True)
assert policyengine_us.__file__.startswith(os.environ["TREE"])
only = tuple(filter(None, os.environ.get("ONLY", "").split(",")))
READ_ONLY = os.environ.get("READ_ONLY") == "1"
os.makedirs(os.environ["OUT"], exist_ok=True)
for case, inputs in CASES.items():
    path = f"{os.environ['OUT']}/{case.replace(' ', '_')}.npz"
    if (only and not case.startswith(only)) or os.path.exists(path):
        continue
    saved = {}
    started = time.time()
    year = 2026
    simulation = Simulation(situation=inputs)
    if READ_ONLY:
        simulation.make_read_only()
    for variable in VARIABLES:
        saved[f"asked|{case}|{variable}"] = np.asarray(
            simulation.calculate(variable, year)
        ).copy()
    for population in simulation.populations.values():
        for name, holder in population._holders.items():
            for key, array in holder._memory_storage._arrays.items():
                array = np.asarray(array)
                if array.dtype.kind == "O":
                    array = array.astype(str)
                saved[f"stored|{case}|{name}|{key}"] = array.copy()
    print(case, round(time.time() - started, 1), "s", len(saved), flush=True)
    np.savez(path + ".part.npz", **saved)
    os.replace(path + ".part.npz", path)
print("files", len(os.listdir(os.environ["OUT"])))
