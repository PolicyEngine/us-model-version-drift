import os, sys
FILES=['policyengine_us/tests/policy/baseline/gov/aca/ptc/aca_ptc.yaml', 'policyengine_us/tests/policy/baseline/gov/aca/ptc/aca_ptc_coverage_family_premium.yaml', 'policyengine_us/tests/policy/baseline/gov/aca/eligibility/is_aca_ptc_eligible.yaml', 'policyengine_us/tests/policy/contrib/aca/ptc_700_fpl_cliff.yaml', 'policyengine_us/tests/policy/contrib/aca/ptc_additional_bracket.yaml', 'policyengine_us/tests/policy/contrib/aca/ptc_simplified_bracket.yaml']
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'repo')
import policyengine_us, policyengine_core
assert policyengine_us.__file__.startswith(root), policyengine_us.__file__
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(root, p) for p in FILES], {"verbose": False}))
