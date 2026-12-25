"""The repository's code checks on this change, then the changed tests against the pull request's previous commit."""
import os
import pathlib
import subprocess
import sys

import policyengine_core

WS = pathlib.Path(__file__).resolve().parent
REPO = WS / "repo"
CORE = pathlib.Path(policyengine_core.__file__).resolve().parent.parent
PREVIOUS = "2d8202be08e4ded765efd819f001009af35bd80f"
T = "policyengine_us/tests/policy/baseline/gov/states/ma/dta/tcap/"
CHANGED = [
    "eaedc/eligibility/non_financial/ma_eaedc_eligible_disabled_dependent.yaml",
    "eaedc/eligibility/non_financial/ma_eaedc_eligible_disabled_dependent_present.yaml",
    "eaedc/income/ma_eaedc_assistance_unit_member.yaml",
    "eaedc/income/ma_eaedc_caretaker_family_member.yaml",
    "eaedc/income/ma_eaedc_separate_applicant.yaml",
    "eaedc/ma_eaedc.yaml",
]
HEALTH = REPO / "policyengine_us/tests/code_health"


def python(code, cwd):
    return subprocess.run([sys.executable, "-I", "-B", "-c", code], cwd=cwd).returncode


print("== code checks", flush=True)
files = [str(p) for p in sorted(HEALTH.glob("test_*.py"))] + [str(HEALTH / "variable_names.py"), str(HEALTH / "parameters.py")]
health = python(f"import sys; sys.path[:0]=[{str(CORE)!r},{str(REPO)!r}]; import pytest; "
                f"sys.exit(pytest.main(['-q','-p','no:cacheprovider','--rootdir={REPO}','--tb=short',*{files!r}]))", REPO)
print("== code checks rc", health, flush=True)

old = pathlib.Path(os.environ["TMPDIR"]) / "previous"
old.mkdir()
archive = subprocess.run(["git", "-C", str(REPO), "archive", PREVIOUS], check=True, capture_output=True).stdout
subprocess.run(["tar", "-x", "-C", str(old)], input=archive, check=True)
paths = []
for name in CHANGED:
    target = old / "new_tests" / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes((REPO / T / name).read_bytes())
    paths.append(str(target))
print("== the changed tests against the previous commit", PREVIOUS, flush=True)
python(f"import sys; sys.path[:0]=[{str(CORE)!r},{str(old)!r}]; import policyengine_us; print(policyengine_us.__file__); "
       "from policyengine_core.tools.test_runner import run_tests; from policyengine_us import CountryTaxBenefitSystem; "
       f"sys.exit(run_tests(CountryTaxBenefitSystem(), {paths!r}, {{'verbose': False}}))", WS)
sys.exit(health)
