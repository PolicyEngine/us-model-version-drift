import os, sys
FILES = ['policyengine_us/tests/policy/baseline/gov/irs/tax/federal_income/net_investment_income.yaml', 'policyengine_us/tests/policy/baseline/gov/states/mi/tax/income/mi_household_resources.yaml', 'policyengine_us/tests/policy/baseline/gov/states/or/tax/income/credits/retirement_income/or_retirement_credit_disallowed_losses.yaml', 'policyengine_us/tests/policy/baseline/gov/states/wi/tax/income/wi_homestead_disqualified_losses.yaml', 'policyengine_us/tests/policy/baseline/household/marginal_tax_rate_on_capital_gains.yaml']
root = sys.argv[1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]) else os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
probe = "policyengine_us/tests/policy/probe.yaml"
if os.path.exists(os.path.join(root, probe)): FILES.append(probe)
import policyengine_us, policyengine_core
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(root, p) for p in FILES], {"verbose": False}))
