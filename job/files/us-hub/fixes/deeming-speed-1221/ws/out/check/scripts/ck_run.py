"""Run the check scripts one after the other, each in its own process on one checkout. CK_STEPS names the list."""
import os, subprocess, sys, time
W = "/w/us-hub/fixes/deeming-speed-1221/ws"
S = f"{W}/out/check/scripts"
CORE = next(p for p in sys.path if "/runtime/core-" in p)
TREES = {"base": f"{W}/deeming-speed-1221-base/ws/repo", "new": f"{W}/repo"}
LISTS = {
    "swap": [("new", "ck_swap.py", {})],  # with ck_stale.py and ck_breaks.py
    "last": [(label, "ck_after.py", {}) for label in ("new", "base")] + [("new", "ck_breaks.py", {})],
    "leads": [(label, "ck_leads.py", {}) for label in ("new", "base")] + [("new", "ck_leads_compare.py", {})]
    + [(label, "ck_probe.py", {"CK_GROUP": "-months"}) for label in ("new", "base")] + [("new", "ck_compare.py", {"CK_GROUP": "-months"})],
    "random": [(label, "ck_leads.py", {"CK_GROUP": "-more", "CK_ONLY": "reforms,changed_later"}) for label in ("new", "base")] + [("new", "ck_leads_compare.py", {"CK_GROUP": "-more"})] + [(label, "ck_probe.py", {}) for label in ("new", "base")] + [("new", "ck_compare.py", {})],
}
print("core", CORE, flush=True)
for label, script, extra in LISTS[os.environ["CK_STEPS"]]:
    code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{TREES[label]!r}]; sys.argv=['{script}']; runpy.run_path({S + '/' + script!r}, run_name='__main__')"
    start = time.time()
    run = subprocess.run([sys.executable, "-I", "-B", "-c", code], env=dict(os.environ, CK_LABEL=label, **extra), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    print(f"== {label} {script} {extra}: rc {run.returncode}, {time.time() - start:.0f}s", flush=True)
    print(run.stdout[-24_000:], flush=True)
print("STEPS DONE", flush=True)
