import os, sys
FILES = ['policyengine_us/tests/policy/baseline/gov/states/nc/ncdhhs/sa/nc_sa_countable_income.yaml', 'policyengine_us/tests/policy/baseline/gov/states/nc/ncdhhs/sa/integration.yaml', 'policyengine_us/tests/policy/baseline/gov/states/nc/ncdhhs/sa/nc_sa.yaml', 'policyengine_us/tests/policy/baseline/gov/states/nc/ncdhhs/sa/nc_sa_countable_for_hud.yaml', 'policyengine_us/tests/policy/baseline/gov/states/nc/ncdhhs/sa/nc_sa_eligible.yaml', 'policyengine_us/tests/policy/baseline/gov/states/nc/ncdhhs/sa/nc_sa_rate.yaml', 'policyengine_us/tests/policy/baseline/gov/states/nc/ncdhhs/lieap/integration.yaml', 'policyengine_us/tests/policy/baseline/gov/usda/school_meals/school_meal_countable_income.yaml']
root = sys.argv[1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]) else os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
probe = "policyengine_us/tests/policy/probe.yaml"
if os.path.exists(os.path.join(root, probe)): FILES.append(probe)
import policyengine_us, policyengine_core
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(root, p) for p in FILES], {"verbose": False}))
