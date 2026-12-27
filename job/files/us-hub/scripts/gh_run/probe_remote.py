"""On a GitHub runner: fetch one commit of policyengine-us that is on GitHub, and run named YAML test files and a probe file against it."""
import os, pathlib, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
CHANGE, FOLDER = os.environ["CHANGE"], os.environ["PROBEDIR"]
TREE = "/w/change-tree"
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", CHANGE]).returncode:
        break
    time.sleep(20)
subprocess.run(["git", "-C", TREE, "checkout", "-q", "FETCH_HEAD"], check=True)
print("commit", subprocess.run(["git", "-C", TREE, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), flush=True)
files = [f for f in (pathlib.Path(FOLDER) / "tests.txt").read_text().split() if (pathlib.Path(TREE) / f).exists()]
probe = pathlib.Path(FOLDER) / "probe.yaml"
if probe.exists():
    shutil.copy(probe, f"{TREE}/policyengine_us/tests/policy/probe.yaml")
    files.append("policyengine_us/tests/policy/probe.yaml")
print(len(files), "test files", flush=True)
code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {TREE!r}]
import policyengine_us, policyengine_core
print('pe-us', policyengine_us.__file__, 'core', policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, p) for p in {files!r}], {{'verbose': False}}))"""
sys.exit(subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode)
