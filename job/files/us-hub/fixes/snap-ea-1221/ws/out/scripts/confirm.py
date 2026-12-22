"""The three test files on the final code, on the code as first built, and on main's code."""
import contextlib, gc, io, os, re
import policyengine_us
from policyengine_us import CountryTaxBenefitSystem
from policyengine_core.tools import test_runner
from policyengine_core.tools.test_runner import run_tests

root = os.path.dirname(policyengine_us.__file__)
W = os.path.dirname(os.path.dirname(root))
V = f"{root}/variables/gov/usda/snap"
EA, BE = "snap_emergency_allotment", "snap_allotment_before_eligibility"
CODE = {
    "final code": {EA: f"{V}/{EA}.py", BE: f"{V}/{BE}.py"},
    "as first built": {EA: f"{W}/out/scripts/main_code/first_build_snap_emergency_allotment.py", BE: f"{W}/out/scripts/main_code/main_snap_allotment_before_eligibility.py"},
    "main": {EA: f"{W}/out/scripts/main_code/main_snap_emergency_allotment.py", BE: f"{W}/out/scripts/main_code/main_snap_allotment_before_eligibility.py"},
}
T = f"{root}/tests/policy/baseline/gov/usda/snap"
FILES = [f"{T}/{name}.yaml" for name in ("snap_emergency_allotment", "snap_min_allotment", "snap_allotment_before_eligibility")]
system = CountryTaxBenefitSystem()
for label, paths in CODE.items():
    for name, path in paths.items():
        ns = {}
        exec(compile(open(path).read(), path, "exec"), ns)
        system.replace_variable(ns[name])
    test_runner._tax_benefit_system_cache.clear()
    gc.collect()
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        run_tests(system, FILES, {"verbose": False})
    print(f"## {label}")
    for t, d in re.findall(r"Test '(.+?)':\n\s+(.+)", out.getvalue()):
        print("   FAILS", t[:100], "|", d[:150])
    print("  ", out.getvalue().strip().splitlines()[-1], flush=True)
print("DONE")
