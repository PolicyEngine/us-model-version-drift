"""Run the YAML files outside the Maine folder that use a Maine household. Runs on a GitHub runner."""
import pathlib, sys
import policyengine_us
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem

REPO = pathlib.Path(policyengine_us.__file__).resolve().parent.parent
FILES = """
policyengine_us/tests/policy/baseline/gov/hhs/chip/chip_federal_share.yaml
policyengine_us/tests/policy/baseline/gov/hhs/chip/is_chip_immigration_status_eligible.yaml
policyengine_us/tests/policy/baseline/gov/hhs/medicaid/eligibility/categories/adult/meets_medicaid_adult_group_child_coverage_requirement.yaml
policyengine_us/tests/policy/baseline/gov/hhs/medicaid/eligibility/categories/is_optional_senior_or_disabled_asset_eligible.yaml
policyengine_us/tests/policy/baseline/gov/hhs/medicaid/eligibility/categories/medicaid_category.yaml
policyengine_us/tests/policy/baseline/gov/hhs/medicaid/eligibility/categories/medicaid_optional_senior_or_disabled_income_limit.yaml
policyengine_us/tests/policy/baseline/gov/hhs/medicaid/eligibility/categories/medicaid_optional_senior_or_disabled_uses_couple_standard.yaml
policyengine_us/tests/policy/baseline/gov/hhs/medicaid/eligibility/categories/medically_needy/is_in_medicaid_medically_needy_category.yaml
policyengine_us/tests/policy/baseline/gov/hhs/medicaid/eligibility/categories/parent/is_parent_for_medicaid_nfc.yaml
policyengine_us/tests/policy/baseline/gov/hhs/medicaid/eligibility/is_medicaid_immigration_status_eligible.yaml
policyengine_us/tests/policy/baseline/gov/hhs/medicaid/income/medicaid_optional_senior_or_disabled_countable_income.yaml
policyengine_us/tests/policy/baseline/gov/hhs/medicare/savings_programs/eligibility/msp_asset_eligible.yaml
policyengine_us/tests/policy/baseline/gov/hhs/tanf/non_cash/meets_tanf_non_cash_gross_income_test.yaml
policyengine_us/tests/policy/baseline/gov/hhs/tanf/non_cash/tanf_non_cash_gross_income_limit.yaml
policyengine_us/tests/policy/baseline/gov/irs/deductions/itemized/salt_and_real_estate/local_state_tax.yaml
policyengine_us/tests/policy/baseline/gov/irs/salt_refund_integration.yaml
policyengine_us/tests/policy/baseline/gov/states/household/modeled_state_unemployment_compensation.yaml
policyengine_us/tests/policy/baseline/gov/states/mn/dcyf/mfip/mn_mfip_gross_unearned_income.yaml
policyengine_us/tests/policy/baseline/gov/states/nd/dhs/tanf/nd_tanf_gross_unearned_income.yaml
policyengine_us/tests/policy/baseline/gov/states/nj/tax/income/main/nj_main_income_tax.yaml
policyengine_us/tests/policy/baseline/gov/states/tax/income/state_income_tax_rebate_adjustment.yaml
policyengine_us/tests/policy/baseline/gov/states/tax/payroll/state_paid_leave_premiums_2027.yaml
policyengine_us/tests/policy/baseline/gov/states/tax/payroll/state_payroll_premium_deduction_share.yaml
policyengine_us/tests/policy/baseline/gov/states/vt/tax/income/agi/subtractions/vt_medical_expense_deductions.yaml
policyengine_us/tests/policy/baseline/gov/states/vt/tax/income/agi/vt_capital_gains_exclusion.yaml
policyengine_us/tests/policy/baseline/gov/states/vt/tax/income/agi/vt_percentage_capital_gains_exclusion.yaml
policyengine_us/tests/policy/baseline/gov/states/wy/dfs/power/wy_power_gross_unearned_income.yaml
policyengine_us/tests/policy/baseline/gov/usda/school_meals/school_meal_breakfast_tier.yaml
policyengine_us/tests/policy/baseline/gov/usda/school_meals/school_meal_countable_income.yaml
policyengine_us/tests/policy/baseline/gov/usda/school_meals/school_meal_lunch_tier.yaml
policyengine_us/tests/policy/baseline/gov/usda/school_meals/school_meal_tier.yaml
policyengine_us/tests/policy/baseline/gov/usda/school_meals/state_has_universal_free_school_meals.yaml
policyengine_us/tests/policy/baseline/gov/usda/snap/income/deductions/snap_utility_allowance_fy2026.yaml
policyengine_us/tests/policy/contrib/congress/afa/afa_other_dependent_credit.yaml
policyengine_us/tests/policy/contrib/congress/tlaib/economic_dignity_for_all_agenda/edaa_end_child_poverty_act.yaml
policyengine_us/tests/policy/contrib/states/me/ld229/me_ld229.yaml
""".split()
print(len(FILES), "files")
sys.exit(run_tests(CountryTaxBenefitSystem(), [str(REPO / f) for f in FILES], {"verbose": False}))
