"""On a GitHub runner: the named tests at the commit, then core's formula check and rules guard against the base commit."""
import os, pathlib, runpy, subprocess, sys

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
base = (F / "base").read_text().split()[0]
try:
    runpy.run_path("/w/us-hub/scripts/gh_run/local_remote.py", run_name="__main__")
    tests = 0
except SystemExit as stop:
    tests = stop.code
probe = pathlib.Path(TREE) / "policyengine_us/tests/policy/probe.yaml"
if probe.exists():
    probe.unlink()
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
    print("#####", " ".join(command), "rc", result.returncode)
    print((result.stdout + result.stderr)[-4000:], flush=True)
    if result.returncode:
        bad.append(command[0])
print("CHECKS SO FAR:", "FAILED " + " ".join(bad) if bad else "both checks passed", "| tests", "FAILED" if tests else "passed", flush=True)
print("CHECKS SUMMARY:", "FAILED " + " ".join(bad) if bad else "both checks passed", "| tests", "FAILED" if tests else "passed")
sys.exit(1 if bad or tests else 0)
