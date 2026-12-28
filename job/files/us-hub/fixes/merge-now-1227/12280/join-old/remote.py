"""On a GitHub runner: the named tests at the commit, core's formula check and rules guard against the base commit, then drawn homes at both commits."""
import os, pathlib, runpy, subprocess, sys
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE, OLD = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree", "/w/base-tree"
base = (F / "base").read_text().split()[0]
try:
    runpy.run_path("/w/us-hub/scripts/gh_run/local_remote.py", run_name="__main__")
    tests = 0
except SystemExit as stop:
    tests = stop.code
subprocess.run(["git", "-C", TREE, "-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "change"], check=True)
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
    print("#####", " ".join(command), "rc", result.returncode); print((result.stdout + result.stderr)[-2500:], flush=True)
    if result.returncode: bad.append(command[0])
print("CHECKS SUMMARY:", "FAILED " + " ".join(bad) if bad else "both checks passed", "| tests", "FAILED" if tests else "passed", flush=True)
subprocess.run(["git", "-C", TREE, "worktree", "add", "-q", "--detach", OLD, base], check=True)
homes, compare = "/w/us-hub/fixes/merge-now-1227/12280/join-old/homes.py", "/w/us-hub/fixes/merge-now-1227/12280/join-old/compare.py"
for tree, out in ((OLD, "/tmp/before.json"), (TREE, "/tmp/after.json")):
    code = f"import sys, os, runpy\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\nsys.argv = ['homes.py', {tree!r}, {out!r}]\nrunpy.run_path({homes!r}, run_name='__main__')"
    result = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    print("homes at", tree, "rc", result.returncode, result.stdout.count("done"), "groups", result.stderr[-1500:] if result.returncode else "", flush=True)
    if result.returncode: bad.append("homes")
if "homes" not in bad and subprocess.run([sys.executable, "-I", "-B", compare, "/tmp/before.json", "/tmp/after.json"]).returncode: bad.append("compare")
print("LAST LINE:", "FAILED " + " ".join(bad) if bad else "checks passed, homes compared", "| tests", "FAILED" if tests else "passed")
sys.exit(1 if bad or tests else 0)
