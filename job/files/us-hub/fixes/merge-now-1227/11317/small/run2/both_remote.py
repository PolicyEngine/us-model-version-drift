"""On a GitHub runner, one after the other: the count of made-up homes with core's formula check (count_remote.py), then the test list at the exact commit (batch_remote.py, in chunks)."""
import os, subprocess, sys
CORE = next(p for p in sys.path if "/runtime/core-" in p); bad = []
for title, script in (("COUNT", os.environ["PROBEDIR"] + "/count_remote.py"), ("TESTS", os.environ["BATCHFILE"])):
    print(f"########## {title}", flush=True)
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys, runpy; sys.path[:0] = [{CORE!r}]; sys.argv = [{script!r}]; runpy.run_path({script!r}, run_name='__main__')"])
    print(f"########## {title} ended with {r.returncode}", flush=True)
    if r.returncode: bad.append(title)
print("SUMMARY of both:", "FAILED " + ", ".join(bad) if bad else "tests passed, count ran without problems"); sys.exit(1 if bad else 0)
