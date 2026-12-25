import os, sys
FILES = ['policyengine_us/tests/policy/baseline/gov/states/ky/dcbs/ktap/income/ky_ktap_dependent_care_disregard.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ky/dcbs/ktap/income/ky_ktap_incapacitated_adult_care_disregard.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ky/dcbs/ktap/ky_ktap.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ky/dcbs/ktap/ky_ktap_attends_school.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ky/dcbs/ktap/ky_ktap_countable_unearned_income.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ky/dcbs/ktap/ky_ktap_edge_cases.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ky/dcbs/ktap/ky_ktap_eligible.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ky/dcbs/ktap/ky_ktap_gross_earned_income.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ky/dcbs/ktap/ky_ktap_gross_unearned_income.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ky/dcbs/ktap/ky_ktap_historical.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ky/dcbs/ktap/ky_ktap_income_eligible.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ky/dcbs/ktap/ky_ktap_is_child.yaml']
root = sys.argv[1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]) else os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
probe = "policyengine_us/tests/policy/probe.yaml"
if os.path.exists(os.path.join(root, probe)): FILES.append(probe)
import policyengine_us, policyengine_core
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(root, p) for p in FILES], {"verbose": False}))
