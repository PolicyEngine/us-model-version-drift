"""The repaired code, one process at a time: each break of a rule, inputs changed after a calculation, and the value recording."""
import os, subprocess, sys, time
W = "/w/us-hub/fixes/deeming-speed-1221/ws"
S = f"{W}/out/scripts"
CORE = next(p for p in sys.path if "/runtime/core-" in p)
for script, extra in [("steps.py", {"STEPS": "breaks"}), ("probe_repair.py", {"PROBE_PARTS": "values:new values:base compare:new", "MOTHER": "48000"}), ("steps.py", {"STEPS": "values"})]:
    if script not in os.environ.get("REPAIR", "steps.py probe_repair.py"):
        continue
    code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{W + '/repo'!r}]; sys.argv=['{script}']; runpy.run_path({S + '/' + script!r}, run_name='__main__')"
    start = time.time()
    run = subprocess.run([sys.executable, "-I", "-B", "-c", code], env=dict(os.environ, **extra), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    print(f"=== {script} {extra}: rc {run.returncode}, {time.time() - start:.0f}s", flush=True)
    print(run.stdout[-60000:], flush=True)
print("REPAIR RUN DONE", flush=True)
