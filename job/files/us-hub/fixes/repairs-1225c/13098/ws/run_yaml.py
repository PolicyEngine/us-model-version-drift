import os, sys
FILES = [
    'policyengine_us/tests/policy/contrib/states/ut/ut_refundable_credits.yaml',
    'policyengine_us/tests/policy/contrib/states/ut/child_poverty_impact_dashboard/eitc/ut_fully_refundable_eitc.yaml',
    'policyengine_us/tests/policy/reform/ut_fully_refundable_eitc.yaml',
    'policyengine_us/tests/policy/contrib/states/ut/ut_refundable_eitc.yaml',
    'policyengine_us/tests/policy/contrib/states/ga/ga_refundable_credits.yaml',
    'policyengine_us/tests/policy/contrib/states/ga/child_poverty_impact_dashboard/eitc/ga_eitc.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/ut/tax/income/credits/ut_eitc.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/ut/tax/income/credits/ut_non_refundable_credit_order.yaml',
    'policyengine_us/tests/policy/contrib/states/ut/ctc/ut_ctc_reform.yaml',
    'policyengine_us/tests/policy/contrib/states/ut/hb210/ut_hb210_s2_marriage_credit.yaml',
]
root = sys.argv[1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]) else os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
probe = "policyengine_us/tests/policy/probe.yaml"
if os.path.exists(os.path.join(root, probe)): FILES.append(probe)
import policyengine_us, policyengine_core
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(root, p) for p in FILES], {"verbose": False}))
