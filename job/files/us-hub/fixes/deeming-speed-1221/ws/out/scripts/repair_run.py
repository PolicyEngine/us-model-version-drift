"""The repaired code: the two breaks still to show, then Python test files, each in a fresh process."""
import os, subprocess, sys, time
W = "/w/us-hub/fixes/deeming-speed-1221/ws"
S = f"{W}/out/scripts"
CORE = next(p for p in sys.path if "/runtime/core-" in p)
files = open(f"{S}/{os.environ['REPAIR_LIST']}").read().strip()
for script, extra in [("steps.py", {"STEPS": "breaks"}), ("regress_rest.py", {"ONLY_FILES": files, "REST_NAME": os.environ["REPAIR_NAME"]})]:
    code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{W + '/repo'!r}]; sys.argv=['{script}']; runpy.run_path({S + '/' + script!r}, run_name='__main__')"
    start = time.time()
    run = subprocess.run([sys.executable, "-I", "-B", "-c", code], env=dict(os.environ, **extra), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    print(f"=== {script}: rc {run.returncode}, {time.time() - start:.0f}s", flush=True)
    print(run.stdout[-60000:], flush=True)
print("REPAIR RUN DONE", flush=True)
