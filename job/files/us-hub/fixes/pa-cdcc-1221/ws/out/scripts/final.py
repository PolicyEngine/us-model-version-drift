"""Check the finished files: the Pennsylvania tax cases, and the formatter and linter on the changed formula."""
import pathlib, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import REPO, TESTS, YAML, fresh

code, log = fresh(YAML, TESTS / "policy/baseline/gov/states/pa/tax")
print("\n".join(line for line in log.splitlines() if " passed" in line or " failed" in line or "pa_cdcc.yaml" in line), flush=True)
changed = REPO / "policyengine_us/variables/gov/states/pa/tax/income/credits/pa_cdcc.py"
ruff = pathlib.Path(sys.executable).parent / "ruff"
for args in (["format", "--check"], ["check"]):
    if ruff.exists():
        done = subprocess.run([ruff, *args, "--no-cache", changed], capture_output=True, text=True, cwd=REPO)
        print("ruff", args[0], "rc", done.returncode, (done.stdout + done.stderr).strip()[-400:], flush=True)
    else:
        print("ruff is not in the environment")
sys.exit(code)
