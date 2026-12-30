"""On a GitHub runner: run policyengine-core's check-formulas for a local commit against the commit it starts from."""
import os, pathlib, subprocess, sys

CORE = next(p for p in sys.path if "/runtime/core-" in p)
HERE = pathlib.Path(__file__).resolve().parent
bad = 0
for name, base in (("a", "d04063b1d0cc4d45b7f37af1c619e52ac8914bec"), ("b", "9ef86e9dd8bf27e43fa2d5823c973d4a02496f8b"),):
    tree = f"/w/check-{name}"
    git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", tree], check=True)
    git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base)
    git("checkout", "-q", "FETCH_HEAD")
    git("apply", "--index", str(HERE / f"{name}.patch"))
    git("-c", "user.name=test", "-c", "user.email=test@example.com", "commit", "-q", "-m", "test")
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([CORE, tree])}
    for CHECK in ("check-formulas", "check-usage"):
        r = subprocess.run([sys.executable, "-B", "-m", "policyengine_core.scripts.policyengine_command", CHECK, "--base-ref", base], cwd=tree, env=env, capture_output=True, text=True)
        print(CHECK, name, base[:10], "exit", r.returncode, "\n", (r.stdout + r.stderr)[-3000:], flush=True)
        bad |= r.returncode
sys.exit(1 if bad else 0)
