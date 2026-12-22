"""Run the new test file, then break the release code one line at a time.

Three parts, all on the core version that COREV picks:

1. every test in the new file, nothing broken;
2. the breaks in breaks_table.py, and three that drop what core reads when a
   recording ends. ONLY="words|words" limits this to matching breaks;
3. what each finding of the review describes: a block that raises inside
   ``released``, with and without the break, and ``release_branch`` called on a
   main simulation.

Every step is one line in out/queue/<LABEL>-<core version>.jsonl.
"""

import json
import os
import re
import sys
import time

W = "/w/us-hub/fixes/branch-release-1221/ws"
sys.path.insert(0, f"{W}/out/scripts")

import policyengine_core
import policyengine_us
import policyengine_us.tools.period_branch as module
import pytest
from policyengine_us import Simulation

from breaks_table import BREAKS, RULES

VERSION = re.search(r"core-([\d.]+)/", policyengine_core.__file__).group(1)
assert module.__file__.startswith(f"{W}/repo/"), module.__file__
LABEL, ONLY = os.environ.get("LABEL", "breaks"), os.environ.get("ONLY", "")
os.makedirs(f"{W}/out/queue", exist_ok=True)
RECORD = f"{W}/out/queue/{LABEL}-{VERSION}.jsonl"
TESTS = f"{W}/repo/policyengine_us/tests/core/test_released_temporary_branches.py"
FUNCTIONS = ["release_branch", "released", "open_temporarily", "temporary_override_branch", "discarded_on_error", "get_override_branch"]
SOURCE = open(module.__file__).read()
LOOP = "            if name in _HELD_OUTSIDE_POPULATIONS or isinstance(value, Population):"
for name in ("tracer", "_dependency_recorder", "_trace"):
    BREAKS[f"{name} is dropped too"] = (LOOP, LOOP.replace("if ", f"if name == '{name}' or "), RULES)
print("core", VERSION, flush=True)


def save(kind, item, result, began):
    line = json.dumps({"kind": kind, "item": item, **result, "seconds": round(time.time() - began, 1)})
    with open(RECORD, "a") as record:
        record.write(line + "\n")
    print("DONE", line, flush=True)


class Results:
    def __init__(self):
        self.failed, self.passed = [], 0

    def pytest_runtest_logreport(self, report):
        if report.failed:
            self.failed.append(report.nodeid.split("::")[-1])
        elif report.when == "call" and report.passed:
            self.passed += 1


def run_tests(*arguments):
    results = Results()
    status = pytest.main(
        [TESTS, "-q", "--no-header", "-p", "no:cacheprovider", "-W", "ignore", *arguments],
        plugins=[results],
    )
    return {"status": int(status), "passed": results.passed, "failed": results.failed}


def code_of(function):
    return getattr(function, "__wrapped__", function)


def broken(old, new, run):
    """``run()`` while ``old`` reads ``new`` in the loaded functions."""
    if old:
        assert SOURCE.count(old) == 1, (old, SOURCE.count(old))
    space = {"__name__": module.__name__}
    exec(compile(SOURCE.replace(old, new) if old else SOURCE, module.__file__, "exec"), space)
    kept = {name: code_of(getattr(module, name)).__code__ for name in FUNCTIONS}
    kept_names = module._HELD_OUTSIDE_POPULATIONS
    for name in FUNCTIONS:
        code_of(getattr(module, name)).__code__ = code_of(space[name]).__code__
    module._HELD_OUTSIDE_POPULATIONS = space["_HELD_OUTSIDE_POPULATIONS"]
    try:
        return run()
    finally:
        for name in FUNCTIONS:
            code_of(getattr(module, name)).__code__ = kept[name]
        module._HELD_OUTSIDE_POPULATIONS = kept_names


began = time.time()
save("file", "every test", run_tests("--tb=short"), began)

for label, (old, new, select) in BREAKS.items():
    if ONLY and not any(words in label for words in ONLY.split("|")):
        continue
    began = time.time()
    save("break", label, broken(old, new, lambda: run_tests("-k", select, "--tb=no", "-rN")), began)

table = {"__name__": "table"}
exec(compile(open(TESTS).read(), TESTS, "exec"), table)
arrays_held, YEAR, AGI = table["arrays_held"], table["YEAR"], table["AGI"]


def small():
    person = {"age": 40, "employment_income": 30_000}
    return Simulation(situation=table["household"]("TX", {"person": person}))


def raising():
    simulation = small()
    try:
        with module.released(simulation.temporary_branch("trial")) as branch:
            branch.calculate(AGI, YEAR)
            raise ZeroDivisionError
    except ZeroDivisionError:
        return {"arrays_left": len(arrays_held(branch)), "branches": list(simulation.branches)}


began = time.time()
save("probe", "released, block raises", raising(), began)
old, new, _ = BREAKS["core's temporary branch is not emptied when the block raises"]
save("probe", "released, block raises, with the break", broken(old, new, raising), began)

simulation = small()
simulation.calculate(AGI, YEAR)
before = len(arrays_held(simulation))
module.release_branch(simulation)
result = {"arrays_before": before, "arrays_after": len(arrays_held(simulation))}
try:
    simulation.calculate(AGI, YEAR)
    result["calculating_afterwards"] = "no error"
except RuntimeError as error:
    result["calculating_afterwards"] = f"RuntimeError: {error}"
save("probe", "release_branch on a main simulation", result, began)

simulation = small()
try:
    with module.released(simulation.temporary_branch(simulation.branch_name)):
        result = {"error": "none"}
except ValueError as error:
    result = {"error": f"ValueError: {error}"[:200]}
result["arrays_after"] = len(arrays_held(simulation))
save("probe", "released under the simulation's own name", result, began)
print("ALL DONE", flush=True)
