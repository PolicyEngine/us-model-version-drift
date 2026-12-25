import os, sys
FILES = [
    "policyengine_us/tests/policy/baseline/gov/irs/tax/federal_income/net_investment_income.yaml",
    "policyengine_us/tests/policy/baseline/gov/irs/tax/federal_income/net_investment_income_excess_business_loss.yaml",
    "policyengine_us/tests/policy/baseline/gov/irs/tax/federal_income/net_investment_income_tax.yaml",
    "policyengine_us/tests/policy/baseline/gov/irs/tax/federal_income/niit_magi.yaml",
    "policyengine_us/tests/policy/baseline/gov/irs/tax/federal_income/dependent_net_investment_income.yaml",
    "policyengine_us/tests/policy/baseline/gov/irs/tax/federal_income/estate_net_investment_income.yaml",
    "policyengine_us/tests/policy/baseline/gov/irs/tax/federal_income/capital_gains/net_capital_gain.yaml",
    "policyengine_us/tests/policy/baseline/gov/irs/income/taxable_income/adjusted_gross_income/irs_gross_income/loss_limited_net_capital_gains_person.yaml",
    "policyengine_us/tests/policy/baseline/gov/irs/income/taxable_income/adjusted_gross_income/schedule_d_capital_gain_distributions.yaml",
    "policyengine_us/tests/policy/baseline/gov/irs/integration/capital_gains_losses.yaml",
    "policyengine_us/tests/policy/baseline/gov/irs/integration/non_sch_d_capital_gains.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/hi/tax/income/alternative_tax/hi_alternative_tax_on_capital_gains.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/il/idor/scretd/il_scretd_age_eligible.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/il/idor/scretd/il_scretd_deferral_amount.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/il/idor/scretd/il_scretd_eligible.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/il/idor/scretd/il_scretd_household_income.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/il/idor/scretd/il_scretd_household_income_loss_repeal.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/il/idor/scretd/il_scretd_income_eligible.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/il/idor/scretd/integration.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/mi/tax/income/mi_household_resources.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/mn/tax/income/mn_niit.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/mn/tax/income/mn_income_tax_before_refundable_credits.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/mn/tax/income/mn_integration.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/ms/tax/income/ms_agi.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/ms/tax/income/ms_agi_adjustments.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/ms/tax/income/ms_loss_limited_net_capital_gains_person.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/or/tax/income/credits/or_ctc.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/or/tax/income/credits/or_ctc_qualifying_income.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/or/tax/income/credits/retirement_income/or_retirement_credit_disallowed_losses.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/wi/tax/income/wi_homestead_disqualified_losses.yaml",
    "policyengine_us/tests/policy/baseline/household/marginal_tax_rate_on_capital_gains.yaml",
]
root = sys.argv[1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]) else os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
probe = "policyengine_us/tests/policy/probe.yaml"
if os.path.exists(os.path.join(root, probe)): FILES.append(probe)
import policyengine_us, policyengine_core
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(root, p) for p in FILES], {"verbose": False}))
