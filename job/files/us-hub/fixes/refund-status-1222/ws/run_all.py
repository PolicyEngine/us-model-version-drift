# The refund rule's tests, the reforms' tests, and the Oregon and household files that read the total.
import subprocess, sys, time
W = "/w/us-hub/fixes/refund-status-1222/ws"; R = W + "/repo"; T = "policyengine_us/tests/policy/"
YAML = ["baseline/gov/irs/credits/refundable_credits_denied_by_immigration_status.yaml", "baseline/gov/states/or/tax/income/subtractions", "baseline/household/income/household/household_refundable_tax_credits.yaml",
        "contrib/refundable_credit_conversion", "contrib/harris/lift/middle_class_tax_credit.yaml", "contrib/harris/rent_relief_act", "contrib/congress/tlaib/end_child_poverty_act.yaml", "contrib/congress/tlaib/boost",
        "contrib/congress/tlaib/economic_dignity_for_all_agenda/edaa_end_child_poverty_act.yaml", "contrib/congress/romney/family_security_act_2024/ctc", "contrib/federal/abolish_federal_income_tax.yaml"]
def run(cmd, name):
    began = time.time(); d = subprocess.run(cmd, capture_output=True, text=True, cwd=R)
    lines = [l for l in (d.stdout + d.stderr).splitlines() if l.strip()]
    print(name, d.returncode, "|", lines[-1][:200] if lines else "", round(time.time() - began), "s", flush=True)
    if d.returncode: print("\n".join(lines[-60:]), flush=True)
    return d.returncode
bad = [n for n in YAML if run([sys.executable, W + "/run_yaml.py", R, T + n], n)]
for n in ("policyengine_us/tests/test_refundable_credits_denied_in_reforms.py", "policyengine_us/tests/test_aggregate_list_integrity.py"):
    if run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", n], n): bad.append(n)
print("RESULT", bad or "good")
