"""Three YAML files #12786 changes (S.770: two cases), then two of them without the two growth lines."""

import os
import subprocess
import sys
from pathlib import Path

W = Path("/w/us-hub/fixes/qbi-active-1222/ws")
REPO = W / "repo"
CORE = next(p for p in sys.path if "/runtime/core-" in p)
T = "policyengine_us/tests/policy/"
EITC = T + "baseline/gov/irs/credits/earned_income/eitc_relevant_investment_income.yaml"
S770 = T + "contrib/congress/s770/s770_active_business_income.yaml"
QBID = T + "baseline/gov/irs/income/taxable_income/deductions/qbid/qualified_business_income_deduction.yaml"
IRA = T + "baseline/gov/irs/ira/policybench_ira.yaml"
print("core", CORE, flush=True)


def tests(label, *files):
    codes = []
    for file in files:
        done = subprocess.run(
            [sys.executable, "-B", str(W / "run_yaml.py"), str(REPO), file],
            env=dict(os.environ, PYTHONPATH=f"{CORE}{os.pathsep}{REPO}"),
            capture_output=True,
            text=True,
        )
        lines = [
            line
            for line in (done.stdout + done.stderr).splitlines()
            if " passed" in line or " failed" in line or line.startswith(("FAILED", "ERROR", "E  "))
        ]
        print(label, "|", file.rsplit("/", 1)[1], "| exit", done.returncode, flush=True)
        print("\n".join(line[:260] for line in lines[-14:]), flush=True)
        if done.returncode and not lines:
            print((done.stdout + done.stderr)[-3000:], flush=True)
        codes.append(done.returncode)
    return codes


# Each S.770 case builds its own rules, so the whole file needs more memory than a
# runner has. Keep the last two cases: one plain, one on growth.
text = (REPO / S770).read_text()
parts = text.split("\n- name:")
kept = [part for part in parts if "Exact threshold is untaxed" in part or "grow at the same rate" in part]
assert len(kept) == 2, len(kept)
(REPO / S770).write_text("".join("- name:" + part + "\n" for part in kept))
asis = tests("as pushed", EITC, S770, IRA)
line = 'uprating = "calibration.gov.irs.soi.partnership_s_corp_income"'
for file in (
    "policyengine_us/variables/gov/contrib/congress/s770/s770_passive_se_income.py",
    "policyengine_us/variables/gov/irs/credits/earned_income/eitc_passive_income_also_in_earned_income.py",
):
    text = (REPO / file).read_text()
    assert text.count(line) == 1, file
    (REPO / file).write_text(text.replace(line, "pass"))
broken = tests("without the two growth lines", EITC, S770)
print("RESULT", "good" if not any(asis) and all(broken) else "LOOK", asis, broken, flush=True)
sys.exit(any(asis) or not all(broken))
