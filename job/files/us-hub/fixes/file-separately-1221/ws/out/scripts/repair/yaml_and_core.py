"""The requested test files, the new cases under changed formulas, and the core tests that use the filing test."""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import MAIN, NAME, NEW, PR, ROOT, swap, tbs, text_formula, use

os.environ["PYTEST_ADDOPTS"] = "-p no:cacheprovider -q --tb=line"
from policyengine_core.tools import test_runner

TESTS = os.path.join(ROOT, "policyengine_us/tests/policy/baseline/gov/")
FILE = "hhs/medicaid/income/" + NAME + ".yaml"


def yaml(label, formula, paths):
    use(formula)
    test_runner._tax_benefit_system_cache.clear()
    print(f"\n#### {label}: {' '.join(paths)}", flush=True)
    code = test_runner.run_tests(tbs, [TESTS + p for p in paths], {"verbose": False})
    print(f"#### {label}: exit code {int(code)}", flush=True)


new = text_formula(NEW, "new")
yaml("NOW", new, [FILE])
yaml("NOW", new, ["hhs/medicaid/income"])
yaml("NOW", new, ["irs/tax_unit_is_required_to_file.yaml", "irs/tax_unit_is_required_to_file_dependents.yaml"])
yaml("NOW", new, ["aca/eligibility"])
yaml("MAIN", text_formula(MAIN, "main"), [FILE])
yaml("PULL REQUEST", text_formula(PR, "pr"), [FILE])
CLAIMED = """(person("is_tax_unit_dependent", period) & ~filer) | (
            in_other_tax_unit
            & person("claimable_as_dependent_on_another_return", period)
        )"""
LISTED = '(person("is_tax_unit_dependent", period) & ~filer)'
CHANGES = {
    "head or spouse role instead of is_aca_filer": ('person("is_aca_filer", period)', 'person("is_tax_unit_head_or_spouse", period)'),
    "any member's unit filing separately": ("separate = filer & (", "separate = ("),
    "no different-unit check on the separate return": ("spouse_files_separately = in_other_tax_unit & (", "spouse_files_separately = married & ("),
    "no different-unit check on the entered claim": ("            in_other_tax_unit\n            & person(\"claimable", "            person(\"claimable"),
    "entered claim ignored": (CLAIMED, LISTED),
    "dependent on another return ignored": (CLAIMED, CLAIMED.replace(LISTED, "(filer & ~filer)")),
    "couple claimed together ignored": (LISTED, "(in_other_tax_unit & ~filer)"),
    "claimed spouse applied in every year": ("dependent & spouse_files_separately, gross_income > 0, required", 'dependent & (spouse_files_separately | (married & (person.marital_unit.sum(~filer | person("claimable_as_dependent_on_another_return", period)) > (~filer | person("claimable_as_dependent_on_another_return", period))))), gross_income > 0, required'),
    "claimed spouse never applied": ("            | spouse_is_claimed\n", ""),
    "separate return never applied outside 2018 to 2025": ("            spouse_files_separately\n            | spouse_is_claimed", "            spouse_is_claimed"),
}
for label, (old, changed) in CHANGES.items():
    yaml("CHANGED, " + label, text_formula(swap(NEW, old, changed), label), [FILE])
use(new)
core = [
    "test_filing_requirement_dependent_invariants", "test_filing_requirement_invariants", "test_dependent_magi_household_income_invariants",
    "test_medicaid_household_income_invariants", "test_claimable_filer_ptc_invariants", "test_disability_filing_invariants",
    "test_dependent_worksheet_earned_income_invariants", "test_parent_links", "test_parent_links_properties", "test_dependent_retirement_income_state_invariants",
]
start = "import sys; sys.path[:0]=%r; import pytest; sys.exit(pytest.main(sys.argv[1:]))" % [p for p in sys.path if "core-" in p or p == ROOT]
for name in core:
    done = subprocess.run([sys.executable, "-c", start, f"--rootdir={ROOT}", f"{ROOT}/policyengine_us/tests/core/{name}.py"], cwd=ROOT, capture_output=True, text=True)
    print(f"\n#### CORE {name}: exit code {done.returncode}\n" + "\n".join(done.stdout.splitlines()[-4:]) + ("\n" + done.stderr[-600:] if done.returncode else ""), flush=True)
print("DONE")
