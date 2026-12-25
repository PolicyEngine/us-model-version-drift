import os, sys
FILES = ['policyengine_us/tests/policy/baseline/gov/states/ar/dhs/tea/ar_tea.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ar/dhs/tea/ar_tea_countable_earned_income.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ar/dhs/tea/ar_tea_countable_income.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ar/dhs/tea/ar_tea_eligible.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ar/dhs/tea/ar_tea_maximum_benefit.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ar/dhs/tea/ar_tea_resources_eligible.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ar/dhs/tea/ar_tea_unit_member.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ar/dhs/tea/ar_tea_vehicle_resources.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ar/dhs/tea/integration.yaml']
root = sys.argv[1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]) else os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
probe = "policyengine_us/tests/policy/probe.yaml"
if os.path.exists(os.path.join(root, probe)): FILES.append(probe)
import policyengine_us, policyengine_core
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(root, p) for p in FILES], {"verbose": False}))
