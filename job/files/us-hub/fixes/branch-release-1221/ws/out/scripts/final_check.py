"""The related test files, then each formula's own case on both trees.

Each test file runs in its own process. The two trees are the original code
(this checkout's HEAD) and the changed code; compare.py then compares every
array bit for bit.
"""

import os
import subprocess
import sys

W = "/w/us-hub/fixes/branch-release-1221/ws"
core = [p for p in sys.path if "/runtime/core-" in p][0]
print("core", core, flush=True)
TESTS = f"{W}/repo/policyengine_us/tests/core"


def python(code, **env):
    return subprocess.run([sys.executable, "-B", "-c", code], env=dict(os.environ, **env)).returncode


for name in (
    "test_override_branches",
    "test_behavioral_response_measurements",
    "test_behavioral_response_measurement_copies",
    "test_tob_branch_lifecycle",
    "test_marginal_rate_branches",
    "test_ssi_annual_income_inputs",
):
    code = (
        f"import sys; sys.path[:0]=['{core}','{W}/repo']; import pytest; "
        f"sys.exit(pytest.main(['{TESTS}/{name}.py','-q','--no-header','--tb=short','-p','no:cacheprovider','-W','ignore']))"
    )
    print("FILE", name, "exit", python(code), flush=True)

orig = f"{W}/tmp/orig"
os.makedirs(orig, exist_ok=True)
subprocess.run(f"git -C {W}/repo archive HEAD | tar -x -C {orig}", shell=True, check=True)
for label, tree in (("orig", orig), ("repo", f"{W}/repo")):
    out = f"{W}/tmp/formulas-{label}"
    code = f"import sys,runpy; sys.path[:0]=['{core}','{tree}']; runpy.run_path('{W}/out/scripts/formula_values.py', run_name='__main__')"
    print("VALUES", label, "exit", python(code, TREE=tree, OUT=out), flush=True)
code = f"import runpy; runpy.run_path('{W}/out/scripts/compare.py', run_name='__main__')"
print("COMPARE exit", python(code, A=f"{W}/tmp/formulas-orig", B=f"{W}/tmp/formulas-repo"), flush=True)
