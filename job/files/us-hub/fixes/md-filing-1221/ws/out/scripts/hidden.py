"""Find existing cases that rest on the filing rule without failing.

Give every filer below the level $1,000,000 of State and county tax wherever
taxable income is positive. Each case that then fails has a filer below the
level whose tax the case reads.
"""
import pathlib
import subprocess
import sys

import policyengine_us

ROOT = pathlib.Path(policyengine_us.__file__).resolve().parent
TAX = ROOT / "variables/gov/states/md/tax/income"
TESTS = ROOT / "tests/policy/baseline"
GATE = 'defined_for = "md_must_file"'
STATE = TAX / "md_income_tax_before_credits.py"
LOCAL = TAX / "local/md_local_income_tax_before_credits.py"
HERE = pathlib.Path(__file__).resolve().parent
rest = [ROOT.parent / name for name in (HERE / "md_yaml_rest.txt").read_text().split()]
RUN = """
import sys
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), sys.argv[1:], {"verbose": False}))
"""
state, local = STATE.read_text(), LOCAL.read_text()
BUMP = """
def loud(tax_unit, period, tax):
    below = ~tax_unit("md_must_file", period) & (tax_unit("md_taxable_income", period) > 0)
    return where(below, 1_000_000, tax)
"""
assert state.count(GATE) == local.count(GATE) == 1
new = state.replace(GATE, "defined_for = StateCode.MD").replace("    def formula(", "    def formula(tax_unit, period, parameters):\n        return loud(tax_unit, period, plain(tax_unit, period, parameters))\n\n\ndef plain(", 1)
start = new.index("\ndef plain(")
head, body = new[:start], new[start:]
body = "\n".join(line[4:] if line.startswith("    ") else line for line in body.split("\n"))
STATE.write_text(head + body + "\n" + BUMP)
adds = local[local.index("    adds = "):]
LOCAL.write_text(
    local.replace(GATE, "defined_for = StateCode.MD").replace(adds, "")
    + "    def formula(tax_unit, period, parameters):\n        NAMES = "
    + adds.split("=", 1)[1].strip().replace("\n    ", "\n        ")
    + "\n        return loud(tax_unit, period, add(tax_unit, period, NAMES))\n" + BUMP)
print(STATE.read_text()[-1400:])
print(LOCAL.read_text()[-1400:])


def report(text):
    name = ""
    for line in text.splitlines():
        if line.rstrip().endswith(".yaml:"):
            name = line.split("/tests/")[-1]
        elif "Test '" in line or "differs from" in line or " passed" in line or "Error" in line:
            print(name if "Test '" in line else "", line.strip()[:220], flush=True)


files = sorted((TESTS / "gov/states/md/tax").rglob("*.yaml")) + sorted((TESTS / "gov/local/md").rglob("*.yaml")) + rest
try:
    plain = [f for f in files if "/contrib/" not in str(f)]
    for k in range(0, len(plain), 15):
        done = subprocess.run([sys.executable, "-c", RUN, *map(str, plain[k : k + 15])], capture_output=True, text=True)
        report(done.stdout + done.stderr)
finally:
    STATE.write_text(state)
    LOCAL.write_text(local)
