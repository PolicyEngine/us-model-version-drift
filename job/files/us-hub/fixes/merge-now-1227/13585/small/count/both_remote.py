"""On a GitHub runner, one after the other: the test list on the change joined with main (local_remote.py), then the count (count_remote.py)."""
import os, subprocess, sys

CORE = next(p for p in sys.path if "/runtime/core-" in p)
bad = []
for title, script, folder in (("TESTS", os.environ["LOCALFILE"], os.environ["PROBEDIR"]), ("COUNT", os.environ["COUNTDIR"] + "/count_remote.py", os.environ["COUNTDIR"])):
    print(f"########## {title}", flush=True)
    code = f"import sys, runpy; sys.path[:0] = [{CORE!r}]; sys.argv = [{script!r}]; runpy.run_path({script!r}, run_name='__main__')"
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], env={**os.environ, "PROBEDIR": folder, "AT": "head"})
    print(f"########## {title} ended with {r.returncode}", flush=True)
    if r.returncode: bad.append(title)
print("SUMMARY of both:", "FAILED " + ", ".join(bad) if bad else "tests passed, count ran without problems")
sys.exit(1 if bad else 0)
