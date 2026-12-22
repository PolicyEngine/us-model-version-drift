"""Run every Pennsylvania YAML test, then the formatter and the linter on the formula."""
import pathlib, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import REPO, TESTS, YAML, fresh

PA = TESTS / "policy/baseline/gov/states/pa"
worst = 0
for target in (PA / "tax/income/credits/pa_cdcc.yaml", PA):
    code, log = fresh(YAML, target)
    worst = max(worst, code)
    print(f"== {target.relative_to(TESTS)}: rc {code}")
    print("\n".join(line[:260] for line in log.splitlines() if line.startswith(("FAILED", "ERROR")) or " passed" in line or " failed" in line), flush=True)
changed = REPO / "policyengine_us/variables/gov/states/pa/tax/income/credits/pa_cdcc.py"
ruff = pathlib.Path(sys.executable).parent / "ruff"
for args in (["format", "--check"], ["check"]):
    done = subprocess.run([ruff, *args, "--no-cache", changed], capture_output=True, text=True, cwd=REPO)
    worst = max(worst, done.returncode)
    print("ruff", args[0], "rc", done.returncode, (done.stdout + done.stderr).strip()[-400:], flush=True)
sys.exit(worst)
