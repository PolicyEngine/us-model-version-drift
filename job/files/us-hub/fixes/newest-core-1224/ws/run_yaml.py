import os, sys
FILES=['policyengine_us/tests/policy/baseline/gov/states/ct/dss/ssp/ct_ssp_person.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ct/dss/ssp/eligibility/ct_ssp_income_eligible.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ct/dss/ssp/income/ct_ssp_unearned_income_disregard.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ct/dss/ssp/integration.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ct/dss/ssp/payment/ct_ssp_personal_needs_allowance.yaml', 'policyengine_us/tests/policy/baseline/gov/states/ct/dss/ssp/payment/ct_ssp_special_needs.yaml', 'policyengine_us/tests/policy/contrib/congress/tlaib/economic_dignity_for_all_agenda/edaa_end_child_poverty_act.yaml', 'policyengine_us/tests/policy/contrib/congress/tlaib/end_child_poverty_act/integration.yaml', 'policyengine_us/tests/policy/contrib/states/tx/rebate/tx_rebate.yaml', 'policyengine_us/tests/policy/reform/dc_power_in_boost_benefit_aggregates.yaml']
root = sys.argv[1]
import policyengine_us, policyengine_core
assert policyengine_us.__file__.startswith(root), policyengine_us.__file__
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(root, p) for p in FILES], {"verbose": False}))
