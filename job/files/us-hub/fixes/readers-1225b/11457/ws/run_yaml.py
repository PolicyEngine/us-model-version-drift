import os, sys
FILES = ['policyengine_us/tests/policy/baseline/gov/states/dc/dhs/power/dc_power_eligible.yaml', 'policyengine_us/tests/policy/baseline/gov/states/dc/dhs/power/dc_power_has_disqualifying_benefits.yaml', 'policyengine_us/tests/policy/baseline/gov/states/dc/dhs/power/dc_power_head_or_spouse_eligible.yaml', 'policyengine_us/tests/policy/baseline/gov/states/dc/dhs/power/dc_power_receives_unemployment_compensation.yaml', 'policyengine_us/tests/policy/baseline/gov/states/dc/dhs/tanf/eligibility/dc_tanf_basic_eligibility_requirements.yaml', 'policyengine_us/tests/policy/baseline/gov/states/dc/dhs/tanf/eligibility/dc_tanf_countable_income.yaml', 'policyengine_us/tests/policy/baseline/gov/states/dc/dhs/tanf/eligibility/dc_tanf_countable_resources.yaml', 'policyengine_us/tests/policy/baseline/gov/states/dc/dhs/tanf/eligibility/dc_tanf_income_eligible.yaml', 'policyengine_us/tests/policy/baseline/gov/states/dc/dhs/tanf/eligibility/dc_tanf_meets_work_requirements.yaml']
root = sys.argv[1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]) else os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
probe = "policyengine_us/tests/policy/probe.yaml"
if os.path.exists(os.path.join(root, probe)): FILES.append(probe)
import policyengine_us, policyengine_core
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(root, p) for p in FILES], {"verbose": False}))
