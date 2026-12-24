import os, sys
FILES=['policyengine_us/tests/policy/baseline/gov/usda/snap/income/snap_unearned_income.yaml']
root = sys.argv[1]
import policyengine_us, policyengine_core
assert policyengine_us.__file__.startswith(root), policyengine_us.__file__
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(root, p) for p in FILES], {"verbose": False}))
