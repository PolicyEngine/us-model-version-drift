"""Run the test files outside gov/hhs and gov/aca that set marital units in a year outside 2018 to 2025.
Report every test in which the new filing answer differs from main's, and every failure under each formula."""
import collections
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from loader import HERE, MAIN, NEW, ROOT, tbs, use

import numpy as np

SHARD = int(os.environ.get("SHARD", "0"))
OF = int(os.environ.get("OF", "1"))
os.environ["PYTEST_ADDOPTS"] = "-p no:cacheprovider -q --tb=line"
from policyengine_core.tools import test_runner

files = [line.strip() for line in open(os.path.join(HERE, "outside_files.txt")) if line.strip()][SHARD::OF]
paths = [os.path.join(ROOT, f) for f in files]
print("files", len(paths), "missing", sum(not os.path.exists(p) for p in paths), flush=True)
calls, moved = collections.Counter(), collections.Counter()


def both(person, period, parameters):
    new = NEW(person, period, parameters)
    old = MAIN(person, period, parameters)
    calls["calls"] += 1
    n = int((np.asarray(new).astype(bool) != np.asarray(old).astype(bool)).sum())
    if n:
        moved[(os.environ.get("PYTEST_CURRENT_TEST", "?")[-160:], str(period), n)] += 1
    return new


use(both)
test_runner._tax_benefit_system_cache.clear()
code = test_runner.run_tests(tbs, paths, {"verbose": False})
print("#### NEW exit code", int(code), "calls of the filing test", dict(calls), flush=True)
print("#### tests where the filing answer differs from main:", len(moved))
for key, n in moved.items():
    print("   MOVED", key, n)
if int(code):
    use(MAIN)
    test_runner._tax_benefit_system_cache.clear()
    code = test_runner.run_tests(tbs, paths, {"verbose": False})
    print("#### MAIN exit code", int(code), flush=True)
use(NEW)
PY = [
    "core/test_aca_ptc_filing_gate_invariants", "core/test_dependent_above_the_line_deductions_invariants",
    "core/test_dependent_elsewhere_head_spouse_swap_invariance", "core/test_medicaid_parent_historical",
    "core/test_spouse_above_the_line_deductions_invariants", "core/test_premium_input_contract",
    "core/test_abolition_periods", "core/test_temporary_comparison_branches",
    "test_ny_medicaid_young_adult_parent_links", "test_income_concept_parity", "test_household_spm_resource_parity",
    "test_modified_agi_add_backs", "test_spm_child_care_subsidy_invariants",
][SHARD::OF]
start = "import sys; sys.path[:0]=%r; import pytest; sys.exit(pytest.main(sys.argv[1:]))" % [p for p in sys.path if "core-" in p or p == ROOT]
for name in PY:
    done = subprocess.run([sys.executable, "-c", start, f"--rootdir={ROOT}", f"{ROOT}/policyengine_us/tests/{name}.py"], cwd=ROOT, capture_output=True, text=True)
    print(f"#### PYTHON {name}: exit code {done.returncode} | " + (done.stdout.splitlines() or [""])[-1], flush=True)
    if done.returncode:
        print(done.stdout[-1500:], done.stderr[-500:])
print("DONE")
