"""On a GitHub runner: fetch a commit of policyengine-us and its base, put the base's student loan formulas beside the commit's, and run draw.py."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
CHANGE, BASE, FOLDER = os.environ["CHANGE"], os.environ["BASECOMMIT"], pathlib.Path(os.environ["DRAWDIR"])
TREE, OLD = "/w/change-tree", pathlib.Path("/w/old-formulas")
subprocess.run(["git", "init", "-q", TREE], check=True)
for commit in (BASE, CHANGE):
    for tried in range(3):
        if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", commit]).returncode:
            break
        time.sleep(20)
subprocess.run(["git", "-C", TREE, "checkout", "-q", CHANGE], check=True)
print("commit", subprocess.run(["git", "-C", TREE, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), "against", BASE, flush=True)
P = "policyengine_us/variables/gov/ed/student_loans/"
HELPER = "policyengine_us.variables.gov.ed.student_loans.student_loan_borrower_income_helpers"
OLD.mkdir()
for path in ("student_loan_borrower_income_helpers", "income_based_repayment/income_based_repayment_payment", "pay_as_you_earn/pay_as_you_earn_payment", "income_contingent_repayment/income_contingent_repayment_payment",
             "save_plan/save_plan_payment", "repayment_assistance_plan/repayment_assistance_plan_applicable_monthly_payment"):
    text = subprocess.run(["git", "-C", TREE, "show", f"{BASE}:{P}{path}.py"], capture_output=True, text=True, check=True).stdout
    name = path.split("/")[-1]
    (OLD / f"{'old_helpers' if name.endswith('helpers') else name}.py").write_text(text.replace(HELPER, "old_helpers"))
import shutil
shutil.copy(FOLDER.parent / "probe.yaml", f"{TREE}/policyengine_us/tests/policy/probe.yaml")
yaml = f"""import os, sys
sys.path[:0] = [{CORE!r}, {TREE!r}]
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{TREE + '/policyengine_us/tests/policy/probe.yaml'!r}], {{'verbose': False}}))"""
print("##### hand cases at the commit", flush=True)
subprocess.run([sys.executable, "-I", "-B", "-c", yaml])
os.remove(f"{TREE}/policyengine_us/tests/policy/probe.yaml")
print("##### draws", flush=True)
code = f"import sys, runpy\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nrunpy.run_path({str(FOLDER / 'draw.py')!r}, run_name='__main__')"
sys.exit(subprocess.run([sys.executable, "-I", "-B", "-c", code], env=dict(os.environ, OLDFORMULAS=str(OLD))).returncode)
