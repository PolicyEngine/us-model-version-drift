"""The hub's batch_remote.py, then Core's own check of new formulas against the base, in the same checked-out tree."""
import os, pathlib, subprocess, sys
F = pathlib.Path(os.environ["PROBEDIR"]); code = 0
space = {"__name__": "__main__"}
try:
    exec(compile((F / "batch_remote_copy.py").read_text(), "batch_remote_copy.py", "exec"), space)
except SystemExit as e:
    code = e.code or 0
core, tree = space["CORE"], space["TREE"]
base = (F / "base").read_text().split()[0]
for name in ("check-formulas", "check-usage"):
    r = subprocess.run([sys.executable, "-B", "-c", f"import sys; sys.path[:0] = [{core!r}, {tree!r}]; sys.argv = ['policyengine-core', {name!r}, '--base-ref', {base!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"],
                       cwd=tree, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": os.pathsep.join([core, tree])})
    print(f"##### {name} rc {r.returncode}:", (r.stdout + r.stderr).strip()[-1500:], flush=True)
    code = code or r.returncode
sys.exit(code)
