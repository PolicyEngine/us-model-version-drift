"""policyengine-us's own tests on this version of Core: every file in tests/core, one process each, then SNAP, TANF and SSI cases.

One of SHARDS parts, chosen by SHARD. A file that fails is run again on Core without the change, so an old failure shows as one.
"""
import glob
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

CORE = "/w/us-hub/fixes/core-mixed-1222/onmaster-ws/repo"
US = "/w/us-hub/fixes/lis-monthly-1221/ws/repo"
RELEASED = tempfile.mkdtemp()  # Core at the commit the change is on
SHARD, SHARDS = int(os.environ["SHARD"]), int(os.environ["SHARDS"])
PYTEST = "import sys,pytest; sys.exit(pytest.main(['-q','--no-header','--tb=short','-p','no:cacheprovider','-W','ignore','--rootdir={us}',sys.argv[1]]))"
YAML = (
    "import sys; from policyengine_core.tools.test_runner import run_tests; from policyengine_us import CountryTaxBenefitSystem; "
    "sys.exit(run_tests(CountryTaxBenefitSystem(), [sys.argv[1]], {{'verbose': False}}))"
)


def run(code, path, core):
    env = dict(os.environ, PYTHONPATH=f"{core}{os.pathsep}{US}")
    done = subprocess.run([sys.executable, "-B", "-c", code.format(us=US), path], env=env, capture_output=True, text=True, cwd=US)
    lines = [line for line in (done.stdout + done.stderr).splitlines() if line.strip()]
    return done.returncode, lines


began, failed = time.time(), []
subprocess.run(f"git -C {CORE} archive HEAD policyengine_core | tar -x -C {RELEASED}", shell=True, check=True)
print("without the change:", subprocess.run(["git", "-C", CORE, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), "changed files:", subprocess.run(["git", "-C", CORE, "status", "--short"], capture_output=True, text=True).stdout.split(), flush=True)
where = run("import policyengine_core, policyengine_us; print(policyengine_core.__file__, policyengine_us.__file__)", "", CORE)[1]
print(where, flush=True)
assert where[-1].split() == [f"{CORE}/policyengine_core/__init__.py", f"{US}/policyengine_us/__init__.py"]
base = f"{US}/policyengine_us/tests/policy/baseline/gov/"
work = [(PYTEST, f) for f in sorted(glob.glob(f"{US}/policyengine_us/tests/core/test_*.py"))]
work.sort(key=lambda item: "ltss_batch4" not in item[1])
work = [(YAML, base + name) for name in ("hhs/medicare/part_d", "hhs/medicare/savings_programs", "ssa/ssi", "usda/snap", "hhs/tanf", "states/ny/otda", "states/ma/dta")] + work

if os.environ["LEFT"]:  # only the files earlier parts didn't finish
    wanted = {f"{US}/{line}" for line in open(CORE + "/../out/" + os.environ.get("LIST", "left.txt")).read().split()}
    work = [item for item in work if item[1] in wanted]
work = work[SHARD::SHARDS]
print(len(work), "files in part", SHARD, "of", SHARDS, flush=True)

def check(item):
    code, path = item
    name = path.removeprefix(US + "/")
    if time.time() - began > 6000:
        return name, "no time left", False
    status, lines = run(code, path, CORE)
    text = f"exit {status} | {lines[-1][:160] if lines else ''}"
    if status in (0, 5):
        return name, text, False
    old, old_lines = run(code, path, RELEASED)
    last = old_lines[-1][:160] if old_lines else ""
    return name, "\n".join([text, *lines[-40:], f"  without the change: exit {old} | {last}"]), old in (0, 5)


with ThreadPoolExecutor(int(os.environ["AT_ONCE"])) as pool:
    for name, text, bad in pool.map(check, work):
        print(name, "|", text, flush=True)
        if bad:
            failed.append(name)
print("RESULT", "good" if not failed else failed, round(time.time() - began), "s", flush=True)
sys.exit(bool(failed))
