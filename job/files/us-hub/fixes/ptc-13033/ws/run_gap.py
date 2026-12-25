import os, sys
FILES=['policyengine_us/tests/policy/baseline/gov/hhs/medicaid/eligibility/categories/adult/meets_medicaid_adult_group_child_coverage_requirement.yaml', 'policyengine_us/tests/policy/baseline/gov/states/co/doi/premium_assistance/co_premium_assistance.yaml', 'policyengine_us/tests/policy/baseline/gov/aca/eligibility/is_aca_marketplace_enrollee.yaml', 'policyengine_us/tests/policy/baseline/gov/states/co/doi/premium_assistance/co_premium_assistance_eligible.yaml', 'policyengine_us/tests/policy/baseline/gov/aca/eligibility/is_aca_ptc_eligible.yaml']
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'repo')
import policyengine_us, policyengine_core
assert policyengine_us.__file__.startswith(root), policyengine_us.__file__
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(root, p) for p in FILES], {"verbose": False}))
