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
new = "np.round(gross_income - threshold, 2) > 0"; assert s.count(new) == 1
open(p, "w").write(s.replace(new, "np.round(gross_income, 2) > threshold"))
code, _ = run("irs/tax_unit_is_required_to_file_dependents.yaml"); print("one side rounded: caught" if code else "one side rounded: MISSED")
open(p, "w").write(s)
print("RESULT", "good" if not bad and code else "bad")
