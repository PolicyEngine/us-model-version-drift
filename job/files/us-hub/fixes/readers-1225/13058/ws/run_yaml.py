import os, sys
FILES = ['policyengine_us/tests/policy/baseline/gov/states/ma/dta/tcap/eaedc/eligibility/non_financial/ma_eaedc_eligible_caretaker_family.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ma/dta/tcap/eaedc/income/ma_eaedc_assistance_unit_member.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ma/dta/tcap/eaedc/income/ma_eaedc_countable_earned_income.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ma/dta/tcap/eaedc/income/ma_eaedc_standard_assistance.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ma/dta/tcap/eaedc/ma_eaedc.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ma/dta/tcap/tafdc/eligibility/non_financial/ma_tafdc_eligible_dependent.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ma/dta/tcap/tafdc/ma_tafdc.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ma/dta/tcap/tafdc/ma_tafdc_payment_standard.yaml']
root = sys.argv[1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]) else os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
probe = "policyengine_us/tests/policy/probe.yaml"
if os.path.exists(os.path.join(root, probe)): FILES.append(probe)
import policyengine_us, policyengine_core
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(root, p) for p in FILES], {"verbose": False}))
