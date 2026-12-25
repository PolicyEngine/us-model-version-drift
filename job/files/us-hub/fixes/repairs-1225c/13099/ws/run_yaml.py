import os, sys
FILES = [
    'policyengine_us/tests/policy/baseline/gov/usda/snap/snap_region.yaml',
    'policyengine_us/tests/policy/baseline/gov/hhs/head_start/head_start_qualifying_months.yaml',
    'policyengine_us/tests/policy/baseline/gov/usda/school_meals/school_meal_daily_subsidy.yaml',
    'policyengine_us/tests/policy/baseline/gov/usda/snap/eligibility/is_snap_eligible.yaml',
    'policyengine_us/tests/policy/baseline/gov/usda/snap/eligibility/meets_snap_categorical_eligibility.yaml',
    'policyengine_us/tests/policy/baseline/gov/usda/snap/snap.yaml',
    'policyengine_us/tests/policy/baseline/gov/usda/snap/integration.yaml',
    'policyengine_us/tests/policy/baseline/gov/usda/snap/snap_max_allotment.yaml',
    'policyengine_us/tests/policy/baseline/gov/usda/snap/snap_min_allotment.yaml',
    'policyengine_us/tests/policy/baseline/gov/usda/snap/snap_normal_allotment.yaml',
    'policyengine_us/tests/policy/baseline/gov/usda/snap/snap_emergency_allotment.yaml',
    'policyengine_us/tests/policy/baseline/gov/usda/snap/fy2027_cola.yaml',
    'policyengine_us/tests/policy/baseline/gov/usda/snap/income/deductions/snap_excess_shelter_expense_deduction.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/dc/tax/income/dc_snap_temporary_local_benefit.yaml',
]
root = sys.argv[1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]) else os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
probe = "policyengine_us/tests/policy/probe.yaml"
if os.path.exists(os.path.join(root, probe)): FILES.append(probe)
import policyengine_us, policyengine_core
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(root, p) for p in FILES], {"verbose": False}))
