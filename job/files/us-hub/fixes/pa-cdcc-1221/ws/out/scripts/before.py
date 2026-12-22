"""Run the new cases against the formula at HEAD, and the cases at HEAD against the new formula."""
import subprocess, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import REPO, TESTS, WS, YAML, fresh

CREDIT = REPO / "policyengine_us/variables/gov/states/pa/tax/income/credits/pa_cdcc.py"
CASES = TESTS / "policy/baseline/gov/states/pa/tax/income/credits/pa_cdcc.yaml"
(WS / "out/before").mkdir(parents=True, exist_ok=True)
for name, path in (("new cases, old formula", CREDIT), ("old cases, new formula", CASES)):
    now = path.read_text()
    old = subprocess.run(["git", "-C", REPO, "show", f"HEAD:{path.relative_to(REPO)}"], check=True, capture_output=True, text=True).stdout
    path.write_text(old)
    try:
        code, log = fresh(YAML, CASES)
    finally:
        path.write_text(now)
    (WS / f"out/before/{name.replace(', ', '-').replace(' ', '_')}.log").write_text(log)
    print(f"== {name}: rc {code}")
    print("\n".join(line[:260] for line in log.splitlines() if line.startswith(("FAILED", "ERROR")) or " passed" in line or " failed" in line), flush=True)
