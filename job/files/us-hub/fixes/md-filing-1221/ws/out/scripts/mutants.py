"""Break each part of the change in turn, run the new tests, and restore the file."""
import pathlib
import re
import subprocess
import sys

import policyengine_us

ROOT = pathlib.Path(policyengine_us.__file__).resolve().parent
TAX = ROOT / "variables/gov/states/md/tax/income"
TESTS = ROOT / "tests/policy/baseline/gov/states/md/tax/income/filing_requirement"
GATE = 'defined_for = "md_must_file"'
OPEN = "defined_for = StateCode.MD"
GROSS = "filing_requirement/md_gross_income.py"
LEVEL = "filing_requirement/md_minimum_filing_level.py"
MUST = "filing_requirement/md_must_file.py"
MUTANTS = [
    ("State tax is not zero below the level", "md_income_tax_before_credits.py", GATE, OPEN),
    ("County tax is not zero below the level", "local/md_local_income_tax_before_credits.py", GATE, OPEN),
    ("Income must exceed the level, not reach it", MUST, "return gross_income >= tax_unit", "return gross_income > tax_unit"),
    ("The federal filing test replaces Maryland's", MUST,
     'return gross_income >= tax_unit("md_minimum_filing_level", period)',
     'return tax_unit("tax_unit_is_required_to_file", period)'),
    ("Social Security counts", GROSS, 'add(tax_unit, period, ["taxable_social_security"])',
     '0 * add(tax_unit, period, ["taxable_social_security"])'),
    ("Maryland additions do not count", GROSS, "federal_gross_income + additions - subtractions", "federal_gross_income - subtractions"),
    ("A dependent's Maryland additions do not count", GROSS, "federal_gross_income + additions - subtractions",
     "federal_gross_income + where(dependent, 0, additions) - subtractions"),
    ("Net income (AGI) replaces gross income", GROSS, 'add(\n            tax_unit, period, ["irs_gross_income"]\n        )',
     'tax_unit("adjusted_gross_income", period)'),
    ("Dependents do not take subtractions", GROSS, 'tax_unit("head_is_dependent_elsewhere", period) & (',
     '(0 * tax_unit("head_is_dependent_elsewhere", period) > 0) & ('),
    ("Dependents in every filing status take subtractions", GROSS,
     "filing_status == filing_status.possible_values.SINGLE", "filing_status == filing_status"),
    ("Everyone takes subtractions", GROSS, 'tax_unit("head_is_dependent_elsewhere", period) & (',
     '(0 * tax_unit("head_is_dependent_elsewhere", period) == 0) & ('),
    ("Social Security comes off a dependent's income twice", GROSS,
     'dependent, tax_unit("md_total_subtractions", period), social_security',
     'dependent, tax_unit("md_total_subtractions", period) + social_security, social_security'),
    ("Excluded foreign income does not count", GROSS, ") + section_911_gross_exclusion(tax_unit, period)", ")"),
    ("Separate filers get the age addition", LEVEL, "separate, 0, aged_count", "separate & False, 0, aged_count"),
    ("Age does not raise the level", LEVEL, "return p.amount[filing_status] + age_addition", "return p.amount[filing_status]"),
    ("A spouse's age does not raise the level", LEVEL, '"aged_spouse", period\n        ).astype(int)', '"aged_spouse", period\n        ).astype(int) * 0'),
    ("Separate filers have no level, as in IRC 6012(a)", LEVEL, "return p.amount[filing_status] + age_addition",
     "return where(separate, 0, p.amount[filing_status]) + age_addition"),
    ("Dependents have the limited federal deduction as their level", LEVEL, "return p.amount[filing_status] + age_addition",
     'return tax_unit("basic_standard_deduction", period) + age_addition'),
    ("The level is the whole federal standard deduction", LEVEL, "return p.amount[filing_status] + age_addition",
     'return tax_unit("standard_deduction", period)'),
]
RUN = """
import sys
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), sys.argv[1:], {"verbose": False}))
"""


def tests():
    done = subprocess.run([sys.executable, "-c", RUN, str(TESTS)], capture_output=True, text=True)
    text = done.stdout + done.stderr
    summary = re.findall(r"=+ (.*(?:passed|failed|error).*) =+", text)
    lines = [line.strip() for line in text.splitlines() if "differs from" in line or "Test '" in line or "Error" in line]
    return done.returncode, (summary or ["no summary"])[-1], lines


code, summary, lines = tests()
print("Unbroken:", summary)
bad = code != 0
survivors = []
for label, name, old, new in MUTANTS:
    path = TAX / name
    before = path.read_text()
    assert before.count(old) == 1, (label, before.count(old))
    path.write_text(before.replace(old, new))
    try:
        code, summary, lines = tests()
    finally:
        path.write_text(before)
    print(f"\n{label} ({name}): {summary}")
    for line in lines[:24]:
        print("    ", line[:230])
    if code == 0:
        survivors.append(label)
code, summary, lines = tests()
print("\nRestored:", summary)
print("Survivors:", survivors)
sys.exit(bool(survivors) or code != 0 or bad)
