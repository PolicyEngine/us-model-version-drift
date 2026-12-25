import gc, os, sys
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
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__, flush=True)
from policyengine_core.tools import test_runner
from policyengine_us import CountryTaxBenefitSystem

# Each reform builds its own copy of the system, and the copies fill the memory limit after about 13 cases.
# So free the old ones before each build, and give each file a process of its own.
build = test_runner._get_tax_benefit_system


def build_after_collecting(*args, **kwargs):
    gc.collect()
    return build(*args, **kwargs)


test_runner._get_tax_benefit_system = build_after_collecting
system = CountryTaxBenefitSystem()
codes = {}
for name in FILES:
    sys.stdout.flush()
    child = os.fork()
    if child == 0:
        code = 99
        try:
            code = int(test_runner.run_tests(system, [os.path.join(root, name)], {"verbose": False}))
        finally:
            sys.stdout.flush()
            os._exit(code)
    codes[name] = os.waitstatus_to_exitcode(os.waitpid(child, 0)[1])
print("\nexit code of each file:")
for name, code in codes.items():
    print(code, name)
sys.exit(max(abs(code) for code in codes.values()))
