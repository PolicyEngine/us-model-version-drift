"""On a GitHub runner: run policyengine-core's check-formulas for two local commits, each against the commit it starts from."""
import os, pathlib, subprocess, sys

CORE = next(p for p in sys.path if "/runtime/core-" in p)
HERE = pathlib.Path(__file__).resolve().parent
bad = 0
for name, base in (("a", "3b711fdd72d1d30c89d9cefe1286f394281a6133"), ("b", "4d642cc294a7511b841eab82c20caa1dfed710b2")):
    tree = f"/w/check-{name}"
    git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", tree], check=True)
    git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base)
    git("checkout", "-q", "FETCH_HEAD")
    git("apply", "--index", str(HERE / f"{name}.patch"))
    git("-c", "user.name=test", "-c", "user.email=test@example.com", "commit", "-q", "-m", "test")
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([CORE, tree])}
    r = subprocess.run([sys.executable, "-B", "-m", "policyengine_core.scripts.policyengine_command", "check-formulas", "--base-ref", base], cwd=tree, env=env, capture_output=True, text=True)
    print(name, base[:10], "exit", r.returncode, "\n", (r.stdout + r.stderr)[-3000:], flush=True)
    bad |= r.returncode
sys.exit(1 if bad else 0)
