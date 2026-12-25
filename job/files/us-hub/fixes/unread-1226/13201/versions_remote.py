"""On a GitHub runner: run the same YAML files against several commits of policyengine-us that are on GitHub."""
import os, pathlib, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
FOLDER = pathlib.Path(os.environ["PROBEDIR"])
for change in os.environ["CHANGES"].split():
    tree = f"/w/tree-{change[:8]}"
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", change]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)
    print("=== commit", subprocess.run(["git", "-C", tree, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), flush=True)
    files = []
    for name in ("probe.yaml", "head_tests.yaml"):
        shutil.copy(FOLDER / name, f"{tree}/policyengine_us/tests/policy/{name}")
        files.append(f"{tree}/policyengine_us/tests/policy/{name}")
    code = f"""import sys
sys.path[:0] = [{CORE!r}, {tree!r}]
import policyengine_us
print('pe-us', policyengine_us.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
system = CountryTaxBenefitSystem()
for name in {files!r}:
    print('--- file', name, flush=True)
    print('result', run_tests(system, [name], {{'verbose': False}}), flush=True)"""
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    for line in (done.stdout + done.stderr[-2000:]).splitlines():
        if line.startswith(("---", "result", "pe-us", "FAILED", "E  ", "ERROR", "=", "____")) or "passed" in line or "failed" in line:
            print(line[:400], flush=True)
