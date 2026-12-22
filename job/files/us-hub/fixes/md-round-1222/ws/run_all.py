# The three filing files on this commit, then the dependents file with last round's one-sided rounding put back.
import os, subprocess, sys
W = "/w/us-hub/fixes/md-round-1222/ws"; R = W + "/repo"
T = "policyengine_us/tests/policy/baseline/gov/"
def run(rel):
    d = subprocess.run([sys.executable, W + "/run_yaml.py", R, T + rel], capture_output=True, text=True, cwd=R)
    lines = [l for l in (d.stdout + d.stderr).splitlines() if l.strip()]
    print(rel, d.returncode, "|", *[l for l in lines if "passed" in l or "failed" in l or "Test '" in l][-6:], flush=True)
    return d.returncode, lines
bad = 0
for rel in ("irs/tax_unit_is_required_to_file.yaml", "irs/tax_unit_is_required_to_file_dependents.yaml", "states/md/tax/income"):
    code, lines = run(rel); bad += bool(code)
    if code: print("\n".join(lines[-40:]))
p = R + "/policyengine_us/variables/gov/irs/tax_unit_is_required_to_file.py"; s = open(p).read()
for name, new, old in (
    ("one side rounded, 2018 to 2025", "np.round(gross_income - threshold, 2) > 0", "np.round(gross_income, 2) > threshold"),
    ("one side rounded, 2026", """np.round(
                gross_income - where(no_exception, exemption_amount, basic_threshold),
                2,
            )
            >= 0""", "np.round(gross_income, 2) >= where(no_exception, exemption_amount, basic_threshold)"),
    ("unearned income not rounded", "(np.round(unearned_income - unearned_income_threshold, 2) > 0)", "(unearned_income > unearned_income_threshold)"),
):
    assert s.count(new) == 1, name
    open(p, "w").write(s.replace(new, old))
    code, _ = run("irs/tax_unit_is_required_to_file_dependents.yaml"); print(name + (": caught" if code else ": MISSED")); bad += not code
open(p, "w").write(s)
# Maryland: a couple under both levels, whose claimable spouse has exactly $1,350 of unearned income.
exec(open(W + "/examples.py").read())
print("RESULT", "bad" if bad else "good")
