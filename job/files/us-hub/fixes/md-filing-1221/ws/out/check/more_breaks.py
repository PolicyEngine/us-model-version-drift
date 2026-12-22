"""More one-line breaks of the change, run against the new and edited tests."""
import pathlib
import re
import subprocess
import sys

import policyengine_us

ROOT = pathlib.Path(policyengine_us.__file__).resolve().parent
TAX = ROOT / "variables/gov/states/md/tax/income"
BASE = ROOT / "tests/policy/baseline"
NEW = BASE / "gov/states/md/tax/income/filing_requirement"
ITEM = BASE / "gov/irs/income/taxable_income/deductions/tax_unit_itemizes.yaml"
INTEGRATION = BASE / "gov/states/md/tax/income/integration_md.yaml"
LEVEL, GROSS = TAX / "filing_requirement/md_minimum_filing_level.py", TAX / "filing_requirement/md_gross_income.py"
STATE, LOCAL = TAX / "md_income_tax_before_credits.py", TAX / "local/md_local_income_tax_before_credits.py"
GATE, OPEN = 'defined_for = "md_must_file"', "defined_for = StateCode.MD"
CASES = [
    ("Neither tax is gated, as on main", [(STATE, GATE, OPEN), (LOCAL, GATE, OPEN)], [ITEM, INTEGRATION]),
    ("Level uses the limited deduction for dependents", [(LEVEL, "return p.amount[filing_status] + age_addition", 'return tax_unit("basic_standard_deduction", period) + age_addition')], [NEW]),
    ("Level uses the whole federal standard deduction", [(LEVEL, "return p.amount[filing_status] + age_addition", 'return tax_unit("standard_deduction", period)')], [NEW]),
    ("A dependent's Maryland additions do not count", [(GROSS, "federal_gross_income + additions - subtractions", "federal_gross_income + where(dependent, 0, additions) - subtractions")], [NEW]),
    ("Net income (AGI) replaces gross income", [(GROSS, 'add(\n            tax_unit, period, ["irs_gross_income"]\n        )', 'tax_unit("adjusted_gross_income", period)')], [NEW]),
]
RUN = """
import sys
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), sys.argv[1:], {"verbose": False}))
"""


def tests(paths):
    done = subprocess.run([sys.executable, "-c", RUN, *map(str, paths)], capture_output=True, text=True)
    text = done.stdout + done.stderr
    summary = re.findall(r"=+ (.*(?:passed|failed|error).*) =+", text)
    lines = [line.strip()[:230] for line in text.splitlines() if "differs from" in line or "Test '" in line or "Error" in line]
    return (summary or ["no summary: " + text[-800:]])[-1], lines


print("Unbroken:", tests([NEW, ITEM, INTEGRATION])[0])
for name, edits, paths in CASES:
    saved = {f: f.read_text() for f, _, _ in edits}
    try:
        for f, old, new in edits:
            t = f.read_text()
            assert t.count(old) == 1, (name, t.count(old))
            f.write_text(t.replace(old, new))
        summary, lines = tests(paths)
    finally:
        for f, t in saved.items():
            f.write_text(t)
    print("\n" + name + ":", summary)
    for line in lines:
        print("    ", line)
