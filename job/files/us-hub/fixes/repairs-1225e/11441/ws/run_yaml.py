import os, sys
FILES = ['policyengine_us/tests/policy/baseline/gov/states/me/dhhs/ccap/copay/me_ccap_parent_fee.yaml', 'policyengine_us/tests/policy/baseline/gov/states/me/dhhs/ccap/eligibility/me_ccap_income_eligible.yaml', 'policyengine_us/tests/policy/baseline/gov/states/me/dhhs/ccap/me_ccap.yaml', 'policyengine_us/tests/policy/baseline/gov/states/me/dhhs/ccap/integration.yaml', 'policyengine_us/tests/policy/baseline/gov/states/me/dhhs/ccap/court_supervision.yaml', 'policyengine_us/tests/policy/baseline/gov/states/me/dhhs/ccap/income/me_ccap_smi.yaml', 'policyengine_us/tests/policy/baseline/gov/states/me/dhhs/ccap/eligibility/me_ccap_eligible.yaml', 'policyengine_us/tests/policy/baseline/gov/states/me/dhhs/ccap/eligibility/me_ccap_eligible_child.yaml', 'policyengine_us/tests/policy/baseline/gov/states/me/dhhs/ccap/eligibility/me_ccap_activity_eligible.yaml', 'policyengine_us/tests/policy/baseline/gov/states/me/dhhs/ccap/payment/me_ccap_market_rate.yaml', 'policyengine_us/tests/policy/baseline/gov/states/me/dhhs/ccap/payment/me_ccap_time_category.yaml', 'policyengine_us/tests/policy/baseline/gov/states/me/dhhs/ccap/payment/me_ccap_region.yaml', 'policyengine_us/tests/policy/baseline/gov/states/me/dhhs/ccap/payment/me_ccap_age_group.yaml']
root = sys.argv[1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]) else os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
probe = "policyengine_us/tests/policy/probe.yaml"
if os.path.exists(os.path.join(root, probe)): FILES.append(probe)
# EXTRA=households or EXTRA=health runs that script first, in its own process.
extra = {"households": "households.py", "health": "health.py"}.get(os.environ.get("EXTRA", ""))
if extra:
    import subprocess
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), extra)
    code = f"import sys,runpy; sys.path[:0]={sys.path[:2]!r}; sys.argv=[{extra!r}]; runpy.run_path({path!r}, run_name='__main__')"
    print(extra, "rc", subprocess.run([sys.executable, "-I", "-B", "-c", code], timeout=900).returncode, flush=True)
    print("changed files", subprocess.run(["git", "-C", root, "status", "--short"], capture_output=True, text=True).stdout or "none", flush=True)
import policyengine_us, policyengine_core
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(root, p) for p in FILES], {"verbose": False}))
