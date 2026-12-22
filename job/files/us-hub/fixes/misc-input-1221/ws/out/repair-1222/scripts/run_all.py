"""One run: worked examples, breaks, the test files that touch the change, then a comparison with main.

Start it with the build workspace's Python runner, and name the files it can't find by itself:
  NEEDS="out/scripts/diff.py out/repair-1222/scripts /w/uk-hub/tools/run_capped.py" TAILN=40 \\
    zsh -f <runner> <ws> script <this file>
Each stage writes out/repair-1222/logs/<stage>.log. STAGES="breaks pytest" runs only those stages.
"""
import os
import subprocess
import sys
import tempfile
import time

if len(sys.argv) > 1 or sys.platform == "darwin":
    sys.exit("run_all.py takes no arguments and runs on a Linux runner only; it starts every stage at once.")

W = "/w/us-hub/fixes/misc-input-1221/ws"
S = W + "/out/repair-1222/scripts"
LOGS = W + "/out/repair-1222/logs"
REPO = W + "/repo"
CORE = "/w/us-hub/runtime/core-3.49.37"
PY = [sys.executable, "-I", "-B"]
CAPPED = ["/usr/bin/python3", "-I", "/w/uk-hub/tools/run_capped.py", "--rss-gb", "4", "--timeout", "60", "--"]
os.makedirs(LOGS, exist_ok=True)
TMP = tempfile.mkdtemp()
PATHS = f"import sys; sys.path[:0]=['{CORE}','{REPO}'];"
B = "policyengine_us/tests/policy/baseline/gov/"
YAML = """irs/income/taxable_income/deductions/itemizing irs/income/taxable_income/deductions/tax_unit_itemizes.yaml
irs/income/taxable_income/deductions/tip_and_overtime_income_deduction.yaml irs/income/taxable_income/deductions/qbid/estate_income_would_be_qualified.yaml
irs/income/taxable_income/deductions/qbid/taxable_income_less_qbid.yaml irs/tax/federal_income/alternative_minimum_tax/income
states/al/tax/income/deductions states/ar/tax/income states/ca/csd/liheap states/ca/tax/income/deductions states/ca/tax/income/alternative_minimum_tax
states/ca/tax/income/ca_income_tax_before_refundable_credits.yaml states/hi/tax/income/deductions states/ia/tax/income/ia_itemized_deductions_unit.yaml
states/ia/tax/income/ia_itemized_deductions_reduction.yaml states/mn/tax/income/mn_amt.yaml states/mn/tax/income/mn_amt_taxable_income.yaml
states/mn/tax/income/mn_itemized_deductions.yaml states/mn/tax/income/mn_itemizing.yaml states/mn/tax/income/mn_integration.yaml
states/mt/tax/income/deductions states/nc/tax/income/deductions states/ny/tax/income/taxable_income/deductions/itemized
states/pa/tax/income/taxable_income states/pa/tax/income/deductions/pa_529_plan_deduction.yaml
states/wi/tax/income/wi_itemized_deduction_credit.yaml states/wi/tax/income/wi_itemized_deduction_credit_section_68.yaml""".split()
TESTS = """core/test_dependent_investment_fees_invariants.py core/test_al_agi_dependent_invariants.py core/test_mn_deduction_invariants.py
core/test_ca_mn_itemized_limitation_properties.py core/test_state_tax_head_spouse_swap_invariance.py unit/test_al_misc_deduction_properties.py
unit/test_ar_misc_casualty_deduction_properties.py unit/test_ar_gambling_properties.py unit/test_nc_claim_of_right_properties.py
core/test_claimable_filer_az_ar_ca_invariants.py""".split()
for p in YAML:
    assert os.path.exists(f"{REPO}/{B}{p}"), p
for p in TESTS:
    assert os.path.exists(f"{REPO}/policyengine_us/tests/{p}"), p


def part(path):
    # Three processes, so no one of them holds every simulation.
    return 1 if path.startswith("irs") else 2 if path.startswith(("states/al", "states/ar", "states/ca")) else 3


STAGES = {
    **{
        f"yaml-{i}": [*PY, "-c", PATHS + f"""
from policyengine_core.tools.test_runner import run_tests
from policyengine_us.system import system
sys.exit(run_tests(system, [{', '.join(repr(f'{REPO}/{B}{p}') for p in YAML if part(p) == i)}], {{'verbose': False}}))"""]
        for i in (1, 2, 3)
    },
    "pytest": [*PY, "-c", PATHS + f"""
import pytest
sys.exit(pytest.main(['-q','-rf','--tb=short','--durations=5','-p','no:cacheprovider','--rootdir={REPO}',{', '.join(repr(f'{REPO}/policyengine_us/tests/{p}') for p in TESTS)}]))"""],
    "examples": [*PY, "-c", PATHS + f"import runpy; runpy.run_path('{S}/examples.py', run_name='__main__')"],
}
wanted = os.environ.get("STAGES", "examples breaks yaml-1 yaml-2 yaml-3 pytest same").split()
for stage in wanted:
    jobs = {stage: STAGES[stage]} if stage in STAGES else {
        f"break-{g}-{k}": [*CAPPED, *PY, f"{S}/break_one.py", REPO, CORE, TMP, g, k]
        for g in ("dependents", "unread") for k in ("yaml", "py")
    } if stage == "breaks" else {
        f"same-{k}": [*PY, f"{S}/break_one.py", REPO, CORE, TMP, g, k] for g, k in (("main", "save"), ("none", "compare"))
    }
    for name, command in jobs.items():
        start = time.time()
        with open(f"{LOGS}/{name}.log", "w") as log:
            code = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, cwd=W).returncode
        tail = [line for line in open(f"{LOGS}/{name}.log").read().splitlines() if line.strip()][-1:]
        print(f"{name}: exit {code}, {time.time() - start:.0f}s | {tail}", flush=True)
