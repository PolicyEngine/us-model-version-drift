"""Run the new tests, then log every branch through a wrapper on get_branch.

Run it with COREV=3.49.38. Each finished step is one line in
out/queue/core-<version>.jsonl, so a run that is cut off can be continued.

The log step wraps ``Simulation.get_branch`` the way a profiler would. For
each formula in the new test file it records every branch opened during one
calculation, then says which ones their parents still hold in ``branches``
when the calculation is about to end, and what the others still hold. It also
lists every ``Simulation.clone`` call that did not come from ``get_branch``.
"""

import gc
import json
import os
import re
import resource
import sys
import time

START = time.time()
W = "/w/us-hub/fixes/branch-release-1221/ws"
sys.path.insert(0, f"{W}/out/scripts")

import policyengine_core
import policyengine_us
import pytest
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation as CoreSimulation
from policyengine_us import Simulation
from situations import CASES, VARIABLES, YEAR

VERSION = re.search(r"core-([\d.]+)/", policyengine_core.__file__).group(1)
assert policyengine_us.__file__.startswith(f"{W}/repo/"), policyengine_us.__file__
RECORD = f"{W}/out/queue/core-{VERSION}.jsonl"
CORE_TESTS = f"{W}/repo/policyengine_us/tests/core"
print("core", policyengine_core.__file__, flush=True)
gc.collect()
gc.freeze()

done = set()
if os.path.exists(RECORD):
    done = {json.loads(line)["item"] for line in open(RECORD)}


def save(item, result, began):
    result = {"item": item, **result, "seconds": round(time.time() - began, 1)}
    with open(RECORD, "a") as f:
        f.write(json.dumps(result) + "\n")
    print("DONE", json.dumps(result)[:600], flush=True)


class Results:
    def __init__(self):
        self.failed, self.passed = [], 0

    def pytest_runtest_logreport(self, report):
        if report.failed:
            self.failed.append(report.nodeid.split("::")[-1])
        elif report.when == "call" and report.passed:
            self.passed += 1


def run_tests(name):
    results = Results()
    status = pytest.main(
        [f"{CORE_TESTS}/{name}", "-q", "--no-header", "-p", "no:cacheprovider"]
        + ["--tb=short", "-W", "ignore"],
        plugins=[results],
    )
    return {"status": int(status), "passed": results.passed, "failed": results.failed}


NEW_TESTS = f"{CORE_TESTS}/test_released_temporary_branches.py"
table = {"__name__": "table"}
exec(compile(open(NEW_TESTS).read(), NEW_TESTS, "exec"), table)


def log_branches(situation, wanted, changes=None, read_only=False):
    """Open branches through a wrapper and report on them at the end."""
    reform = Reform.from_dict(changes, country_id="us") if changes else None
    simulation = Simulation(situation=situation, reform=reform)
    if read_only:
        simulation.make_read_only()
    opened, elsewhere, inside = [], [], []
    get_branch, clone = CoreSimulation.get_branch, CoreSimulation.clone
    calculate = CoreSimulation._calculate
    report = {}

    def logged_get_branch(self, *args, **kwargs):
        before = set(map(id, self.branches.values()))
        inside.append(self)
        try:
            branch = get_branch(self, *args, **kwargs)
        finally:
            inside.pop()
        if branch is not self and id(branch) not in before:
            opened.append((self, branch.branch_name, branch))
        return branch

    def logged_clone(self, *args, **kwargs):
        if not inside:
            elsewhere.append(sys._getframe(1).f_code.co_name)
        return clone(self, *args, **kwargs)

    def logged_calculate(self, name, *args, **kwargs):
        result = calculate(self, name, *args, **kwargs)
        if self is simulation and name == wanted[-1][0] and self._open_frames:
            held, gone, full = [], [], []
            for parent, branch_name, branch in opened:
                if parent.branches.get(branch_name) is branch:
                    held.append(branch_name)
                else:
                    gone.append(branch_name)
                    if table["arrays_held"](branch):
                        full.append(branch_name)
            report.update(
                opened=len(opened),
                still_in_branches=sorted(set(held)),
                removed=sorted(set(gone)),
                removed_but_holding_arrays=sorted(set(full)),
                clones_not_from_get_branch=sorted(set(elsewhere)),
            )
        return result

    CoreSimulation.get_branch = logged_get_branch
    CoreSimulation.clone = logged_clone
    CoreSimulation._calculate = logged_calculate
    try:
        for variable, when in wanted:
            simulation.calculate(variable, when)
    finally:
        CoreSimulation.get_branch = get_branch
        CoreSimulation.clone = clone
        CoreSimulation._calculate = calculate
    return report


STEPS = {"test_released_temporary_branches.py": None}
for name, (situation, variable, when, _, changes) in table["FORMULAS"].items():
    for read_only in (False, True):
        STEPS[f"log: {name}{' read-only' if read_only else ''}"] = (
            situation,
            [(variable, when)],
            changes,
            read_only,
        )
for case, situation in list(CASES.items())[::5]:
    STEPS[f"log: seven variables, {case}"] = (situation, [(v, YEAR) for v in VARIABLES])
STEPS["test_tob_branch_lifecycle.py"] = None
STEPS["test_behavioral_response_measurements.py"] = None

for item, arguments in STEPS.items():
    if item in done:
        continue
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9
    if time.time() - START > 1500 or peak > 4.5:
        print(f"stopping before {item}: {time.time() - START:.0f} s, {peak:.1f} GB peak")
        break
    began = time.time()
    save(item, run_tests(item) if arguments is None else log_branches(*arguments), began)
    gc.collect()
else:
    print("ALL DONE", flush=True)
