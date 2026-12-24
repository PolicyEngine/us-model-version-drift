import os, sys
FILES=['policyengine_us/tests/policy/baseline/gov/irs/credits/earned_income/eitc_investment_income_eligible.yaml', 'policyengine_us/tests/policy/baseline/gov/irs/credits/earned_income/eitc_phase_out_start.yaml', 'policyengine_us/tests/policy/baseline/gov/irs/credits/earned_income/eitc_eligible.yaml', 'policyengine_us/tests/policy/baseline/gov/states/nj/tax/income/credits/eitc/nj_eitc.yaml', 'policyengine_us/tests/policy/baseline/gov/states/wa/tax/income/credits/wa_working_families_tax_credit.yaml', 'policyengine_us/tests/policy/baseline/gov/states/wa/tax/income/credits/wa_working_families_tax_credit_federal_reform.yaml']
root = sys.argv[1]
import policyengine_us, policyengine_core
assert policyengine_us.__file__.startswith(root), policyengine_us.__file__
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(root, p) for p in FILES], {"verbose": False}))
