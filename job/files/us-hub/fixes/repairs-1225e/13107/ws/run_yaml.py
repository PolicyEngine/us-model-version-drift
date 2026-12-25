import os, sys
FILES = ['policyengine_us/tests/policy/baseline/gov/hhs/medicaid/emergency_medicaid/is_emergency_medicaid_eligible.yaml', 'policyengine_us/tests/policy/baseline/gov/hhs/medicaid/emergency_medicaid/integration.yaml', 'policyengine_us/tests/policy/baseline/gov/hhs/medicaid/eligibility/is_medicaid_ineligible_due_to_work_requirement.yaml']
root = sys.argv[1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]) else os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
probe = "policyengine_us/tests/policy/probe.yaml"
if os.path.exists(os.path.join(root, probe)): FILES.append(probe)
import policyengine_us, policyengine_core
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
code = run_tests(CountryTaxBenefitSystem(), [os.path.join(root, p) for p in FILES], {"verbose": False})
print("code of the test files:", code, flush=True)
if os.environ.get("TABLES"):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from before_after import table, tests_on_main_formula
    table()
    tests_on_main_formula(root)
sys.exit(code)
