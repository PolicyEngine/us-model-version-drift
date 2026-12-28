"""On a GitHub runner: the named tests at the commit, core's formula check and rules guard against the base commit, and a count of 1,500 made-up families on three versions."""
import os, pathlib, runpy, subprocess, sys

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
COUNT = "/w/us-hub/fixes/merge-now-1227/11508/closing-main/run/count.py"
BEFORE = "a92f90858643ab3b0bbc35414aded10b529be203"
base = (F / "base").read_text().split()[0]
try:
    runpy.run_path("/w/us-hub/scripts/gh_run/local_remote.py", run_name="__main__")
    tests = 0
except SystemExit as stop:
    tests = stop.code
probe = pathlib.Path(TREE) / "policyengine_us/tests/policy/probe.yaml"
if probe.exists():
    probe.unlink()
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True)
git("-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "change")
bad = []
for command in (["check-formulas"], ["rules", "guard"]):
    code = f"""import sys, os
sys.path[:0] = [{CORE!r}, {TREE!r}]
os.chdir({TREE!r})
from importlib.metadata import distributions
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', *{command!r}, '--base-ref', {base!r}]
sys.exit(entry.load()())"""
    result = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    print("#####", " ".join(command), "rc", result.returncode)
    print((result.stdout + result.stderr)[-4000:], flush=True)
    if result.returncode:
        bad.append(command[0])
print("CHECKS SUMMARY:", "FAILED " + " ".join(bad) if bad else "both checks passed", "| tests", "FAILED" if tests else "passed", flush=True)
# The count: main, the change before the join, the joined change.
git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", BEFORE)
git("worktree", "add", "-q", "--detach", "/w/before-tree", BEFORE)
git("worktree", "add", "-q", "--detach", "/w/main-tree", base)
step = lambda *a: subprocess.run([sys.executable, "-I", "-B", COUNT, *a], check=True)
step("draw", "/tmp/homes.json")
runs = [subprocess.Popen([sys.executable, "-I", "-B", COUNT, "run", tree, CORE, "/tmp/homes.json", out]) for tree, out in
        (("/w/main-tree", "/tmp/main.json"), ("/w/before-tree", "/tmp/before.json"), (TREE, "/tmp/joined.json"))]
if any(r.wait() for r in runs):
    sys.exit("the count stopped")
print("##### COUNT", flush=True)
step("compare", "/tmp/homes.json", "/tmp/main.json", "/tmp/before.json", "/tmp/joined.json")
sys.exit(1 if bad or tests else 0)
