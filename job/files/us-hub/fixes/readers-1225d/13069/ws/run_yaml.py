import os, sys
FILES = ['policyengine_us/tests/policy/baseline/gov/ssa/social_security/multiyear_integration.yaml', 'policyengine_us/tests/policy/baseline/gov/ssa/social_security/ss_pia.yaml', 'policyengine_us/tests/policy/baseline/gov/ssa/social_security/ss_retirement_age_adjustment_factor.yaml', 'policyengine_us/tests/policy/baseline/gov/ssa/social_security/ss_retirement_benefit_before_earnings_test.yaml', 'policyengine_us/tests/policy/baseline/gov/ssa/social_security/ss_wep_reduction.yaml']
root = sys.argv[1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]) else os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
probe = "policyengine_us/tests/policy/probe.yaml"
if os.path.exists(os.path.join(root, probe)): FILES.append(probe)
import policyengine_us, policyengine_core
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(root, p) for p in FILES], {"verbose": False}))
