"""The repository's code checks on this change, then this change against the previous repair: the changed tests, and homes with reported units."""
import json
import os
import pathlib
import shutil
import subprocess
import sys

import policyengine_core

WS = pathlib.Path(__file__).resolve().parent
REPO = WS / "repo"
CORE = pathlib.Path(policyengine_core.__file__).resolve().parent.parent
E = "policyengine_us/variables/gov/states/ma/dta/tcap/eaedc"
T = "policyengine_us/tests/policy/baseline/gov/states/ma/dta/tcap/eaedc/"
CHANGED = [
    "eligibility/non_financial/ma_eaedc_carer_applicant.yaml",
    "eligibility/non_financial/ma_eaedc_eligible_disabled_dependent.yaml",
    "eligibility/non_financial/ma_eaedc_eligible_disabled_dependent_present.yaml",
    "income/ma_eaedc_caretaker_family_balance.yaml",
    "income/ma_eaedc_deemed_spouse_income.yaml",
    "income/ma_eaedc_separate_applicant.yaml",
    "income/ma_eaedc_standard_assistance.yaml",
]
HEALTH = REPO / "policyengine_us/tests/code_health"
TMP = pathlib.Path(os.environ["TMPDIR"])


def python(code, cwd):
    return subprocess.run([sys.executable, "-I", "-B", "-c", code], cwd=cwd).returncode


print("== code checks", flush=True)
files = [str(p) for p in sorted(HEALTH.glob("test_*.py"))] + [str(HEALTH / "variable_names.py"), str(HEALTH / "parameters.py")]
health = python(f"import sys; sys.path[:0]=[{str(CORE)!r},{str(REPO)!r}]; import pytest; "
                f"sys.exit(pytest.main(['-q','-p','no:cacheprovider','--rootdir={REPO}','--tb=short',*{files!r}]))", REPO)
print("== code checks rc", health, flush=True)

old = TMP / "previous"
shutil.copytree(REPO, old, ignore=shutil.ignore_patterns(".git", "__pycache__"))
shutil.rmtree(old / E)
shutil.copytree(WS / "previous_eaedc", old / E)
results = {}
for name, tree in (("previous", old), ("now", REPO)):
    target = TMP / f"{name}.json"
    rc = python(f"import sys, runpy; sys.path[:0]=[{str(CORE)!r},{str(tree)!r}]; import policyengine_us; print(policyengine_us.__file__, flush=True); "
                f"sys.argv=['check_reported.py',{str(target)!r}]; runpy.run_path({str(WS / 'check_reported.py')!r}, run_name='__main__')", WS)
    print("== reported homes,", name, "rc", rc, flush=True)
    results[name] = json.loads(target.read_text())
different = {v: sum(a != b for a, b in zip(results["previous"][v], results["now"][v])) for v in results["now"]}
print("== reported homes that differ from the previous repair", different, flush=True)

paths = []
for name in CHANGED:
    target = old / "new_tests" / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes((REPO / T / name).read_bytes())
    paths.append(str(target))
print("== the changed tests against the previous repair", flush=True)
python(f"import sys; sys.path[:0]=[{str(CORE)!r},{str(old)!r}]; import policyengine_us; print(policyengine_us.__file__); "
       "from policyengine_core.tools.test_runner import run_tests; from policyengine_us import CountryTaxBenefitSystem; "
       f"sys.exit(run_tests(CountryTaxBenefitSystem(), {paths!r}, {{'verbose': False}}))", WS)
sys.exit(health or any(different.values()))
