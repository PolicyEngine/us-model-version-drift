"""On a GitHub runner: not used here: the branch's last main commit and at the branch's head, and main's formula check on the branch's formulas."""
import json, os, pathlib, random, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
BASE, HEAD, MAIN = "8d9e212d3ee96b13511a7a4bd53032e42ea135aa", "37f43ef78431406b1573921b4bfa048f0b65610f", "94a20473f0bdd348988abac716866786778ceee9"
W = pathlib.Path("/w/three"); W.mkdir(exist_ok=True)

def tree(sha):
    d = W / sha[:8]
    if not d.exists():
        subprocess.run(["git", "init", "-q", str(d)], check=True)
        for tried in range(3):
            if not subprocess.run(["git", "-C", str(d), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
                break
            time.sleep(20)
        subprocess.run(["git", "-C", str(d), "checkout", "-q", "FETCH_HEAD"], check=True)
        print("tree", sha[:10], subprocess.run(["git", "-C", str(d), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), flush=True)
    return d

m, h = tree(MAIN), tree(HEAD)
names = subprocess.run(["git", "-C", str(h), "ls-files", "policyengine_us/variables"], capture_output=True, text=True).stdout.split()
CHANGED = """policyengine_us/variables/gov/irs/credits/claim_of_right/income_tax_if_claiming_claim_of_right_credit.py
policyengine_us/variables/gov/irs/credits/claim_of_right/income_tax_if_claiming_claim_of_right_deduction.py
policyengine_us/variables/gov/irs/income/taxable_income/deductions/tax_unit_itemizes.py
policyengine_us/variables/gov/local/ny/nyc/tax/income/credits/household/nyc_household_credit.py
policyengine_us/variables/gov/states/ny/tax/income/credits/college_tuition/ny_college_tuition_credit_eligible.py
policyengine_us/variables/gov/states/ny/tax/income/credits/college_tuition/ny_elects_tuition_credit_when_itemizing.py
policyengine_us/variables/gov/states/ny/tax/income/credits/ny_household_credit_potential.py
policyengine_us/variables/gov/states/ny/tax/income/ny_allowable_college_tuition_expenses.py
policyengine_us/variables/gov/states/ny/tax/income/ny_tax_unit_is_required_to_file.py
policyengine_us/variables/gov/states/ny/tax/income/taxable_income/deductions/itemized/ny_college_tuition_deduction.py
policyengine_us/variables/gov/states/ny/tax/income/taxable_income/deductions/itemized/ny_itemized_election_applies.py
policyengine_us/variables/gov/states/ny/tax/income/taxable_income/deductions/itemized/ny_itemizes.py
policyengine_us/variables/gov/states/ny/tax/income/taxable_income/ny_deductions.py
policyengine_us/variables/household/demographic/tax_unit/separate_filer_itemizes.py""".split()
for f in CHANGED:
    (m / f).write_text((h / f).read_text())
(m / "policyengine_us/tools/general.py").write_text((pathlib.Path(__file__).parent / "general_merged.py").read_text())
git = ["git", "-C", str(m), "-c", "user.name=t", "-c", "user.email=t@example.com"]
subprocess.run([*git, "add", "-A"], check=True); subprocess.run([*git, "commit", "-q", "-m", "overlay"], check=True)
c = subprocess.run([sys.executable, "-c", f"import sys\nsys.path.insert(0, {CORE!r})\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {MAIN!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"], cwd=m, capture_output=True, text=True)
text = c.stdout + c.stderr; print("##### formula check: ended with", c.returncode, "lines", text.count("\n")); print(text[:9000]); print("...\n" + text[-2500:])
print("DONE")
