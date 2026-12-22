"""Every Maryland test, the other files this change edits, the two household scripts. One process each."""
import os
import subprocess
import sys

W = "/w/us-hub/fixes/md-filing-1221/ws"
B = "policyengine_us/tests/policy/baseline/"
failed = []
for name, args in [
    ("Maryland tax", [W + "/run_yaml.py", W + "/repo", B + "gov/states/md/tax"]),
    ("Maryland counties", [W + "/run_yaml.py", W + "/repo", B + "gov/local/md"]),
    ("itemizing", [W + "/run_yaml.py", W + "/repo", B + "gov/irs/income/taxable_income/deductions/tax_unit_itemizes.yaml"]),
    ("local tax", [W + "/run_yaml.py", W + "/repo", B + "household/income/spm_unit/spm_unit_local_tax.yaml"]),
    ("grid", [W + "/out/scripts/grid.py"]),
    ("statute", [W + "/out/scripts/statute.py"]),
]:
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([W + "/repo"] + [p for p in sys.path if "/runtime/" in p]))
    done = subprocess.run([sys.executable, *args], capture_output=True, text=True, env=env)
    print(f"== {name}: exit {done.returncode}", (done.stdout + done.stderr)[-6000:], sep="\n", flush=True)
    if done.returncode:
        failed.append(name)
print("FAILED:" if failed else "all passed", failed or "")
sys.exit(bool(failed))
