import os, sys
FILES = ['policyengine_us/tests/policy/baseline/gov/states/va/dss/tanf/eligibility/va_tanf_eligibility.yaml', 'policyengine_us/tests/policy/baseline/gov/states/va/dss/tanf/eligibility/va_tanf_income_eligibility.yaml', 'policyengine_us/tests/policy/baseline/gov/states/va/dss/tanf/eligibility/va_up_tanf_eligibility.yaml', 'policyengine_us/tests/policy/baseline/gov/states/va/dss/tanf/income/va_tanf_childcare_deduction.yaml', 'policyengine_us/tests/policy/baseline/gov/states/va/dss/tanf/income/va_tanf_countable_earned_income.yaml', 'policyengine_us/tests/policy/baseline/gov/states/va/dss/tanf/income/va_tanf_countable_unearned_income.yaml', 'policyengine_us/tests/policy/baseline/gov/states/va/dss/tanf/integration.yaml', 'policyengine_us/tests/policy/baseline/gov/states/va/dss/tanf/va_tanf.yaml', 'policyengine_us/tests/policy/baseline/gov/states/va/dss/tanf/va_tanf_grant_standard.yaml', 'policyengine_us/tests/policy/baseline/gov/states/va/dss/tanf/va_tanf_need_standard.yaml', 'policyengine_us/tests/policy/baseline/gov/states/va/dss/tanf/va_tanf_up_grant_standard.yaml']
root = sys.argv[1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]) else os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
probe = "policyengine_us/tests/policy/probe.yaml"
if os.path.exists(os.path.join(root, probe)): FILES.append(probe)
import policyengine_us, policyengine_core
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(root, p) for p in FILES], {"verbose": False}))
