import os, sys
FILES = [
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/assistance_unit/tx_tanf_age_eligible_child.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/assistance_unit/tx_tanf_assistance_unit_size.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/assistance_unit/tx_tanf_categorically_eligible_person.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/assistance_unit/tx_tanf_eligible_child.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/assistance_unit/tx_tanf_eligible_parent.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/eligibility/tx_tanf_budgetary_needs.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/eligibility/tx_tanf_budgetary_needs_test.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/eligibility/tx_tanf_caretaker_type.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/eligibility/tx_tanf_eligible.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/eligibility/tx_tanf_income_eligible.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/eligibility/tx_tanf_recognizable_needs_test.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/eligibility/tx_tanf_resources_eligible.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/income/deductions/tx_tanf_child_support_deduction.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/income/deductions/tx_tanf_dependent_care_deduction.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/income/earned/tx_tanf_countable_earned_income.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/income/earned/tx_tanf_earned_income_after_disregard_person.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/income/tx_tanf_income_for_budgetary_needs_test.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/income/unearned/tx_tanf_countable_unearned_income.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/income/unearned/tx_tanf_gross_unearned_income.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/integration.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/ottanf/tx_ottanf.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/ottanf/tx_ottanf_crisis_criteria.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/ottanf/tx_ottanf_eligible.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/resources/tx_tanf_countable_resources.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/tx_regular_tanf.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/tx_tanf.yaml',
    'policyengine_us/tests/policy/baseline/gov/states/tx/tanf/tx_tanf_payment_standard.yaml',
    'policyengine_us/tests/policy/baseline/partners/analytics_coverage/edge_cases/state/tx/ccs.yaml',
    'policyengine_us/tests/policy/baseline/partners/analytics_coverage/edge_cases/state/tx/ceap.yaml',
    'policyengine_us/tests/policy/baseline/partners/analytics_coverage/edge_cases/state/tx/dart.yaml',
    'policyengine_us/tests/policy/baseline/partners/analytics_coverage/edge_cases/state/tx/fpp.yaml',
    'policyengine_us/tests/policy/baseline/partners/analytics_coverage/edge_cases/state/tx/harris_rides.yaml',
    'policyengine_us/tests/policy/baseline/partners/analytics_coverage/edge_cases/state/tx/tanf.yaml',
    'policyengine_us/tests/policy/baseline/partners/analytics_coverage/signatures/tx.yaml',
]
root = sys.argv[1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]) else os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
probe = "policyengine_us/tests/policy/probe.yaml"
if os.path.exists(os.path.join(root, probe)): FILES.append(probe)
import policyengine_us, policyengine_core
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
yaml_result = int(run_tests(CountryTaxBenefitSystem(), [os.path.join(root, p) for p in FILES], {"verbose": False}))
print("yaml result", yaml_result, flush=True)
import subprocess
health = os.environ.get("HEALTH", "policyengine_us/tests/code_health/test_source_conflicts.py")
code = f"import sys, pytest; sys.path[:0] = {sys.path[:2]!r}; sys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--rootdir={root}', {health!r}]))"
health_result = subprocess.run([sys.executable, "-c", code], cwd=root).returncode
print("health result", health_result, health, flush=True)
sys.exit(yaml_result or health_result)
