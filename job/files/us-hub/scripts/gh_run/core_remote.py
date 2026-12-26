"""On a GitHub runner: fetch one commit of policyengine-core that is on GitHub, run the named Python test files, a probe file (probe_core.py, pytest) and, if wanted, YAML test files of policyengine-us at main with that core. US + core hub."""
import os, pathlib, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)   # brings the dependencies' versions; the code comes from the commit
CHANGE, FOLDER, US = os.environ["CHANGE"], pathlib.Path(os.environ["PROBEDIR"]), os.environ.get("USCOMMIT", "")


def fetch(repo, commit, tree):
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", f"https://github.com/PolicyEngine/{repo}", commit]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)
    print(repo, subprocess.run(["git", "-C", tree, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), flush=True)


TREE = "/w/core-tree"
fetch("policyengine-core", CHANGE, TREE)
files = [f for f in (FOLDER / "tests.txt").read_text().split() if (pathlib.Path(TREE) / f).exists()]
if (FOLDER / "probe_core.py").exists():
    shutil.copy(FOLDER / "probe_core.py", f"{TREE}/tests/core/test_probe_core.py"); files.append("tests/core/test_probe_core.py")
env = {**os.environ, "PYTHONPATH": TREE, "PYTHONDONTWRITEBYTECODE": "1"}
print(len(files), "test files", flush=True)
bad = 0
if files:
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x" if os.environ.get("STOPFIRST") else "-q", *files], cwd=TREE, env=env).returncode; bad |= r not in (0, 5); print("core tests:", "PASSED" if r == 0 else f"code {r}", flush=True)
ustests = FOLDER / "us_tests.txt"
if US and ustests.exists():
    fetch("policyengine-us", US, "/w/us-tree")
    ys = [f"/w/us-tree/{f}" for f in ustests.read_text().split() if (pathlib.Path("/w/us-tree") / f).exists()]
    code = f"""import sys
sys.path[:0] = [{TREE!r}, '/w/us-tree']
import policyengine_us, policyengine_core
print('pe-us', policyengine_us.__file__, 'core', policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), {ys!r}, {{'verbose': False}}))"""
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode; bad |= r != 0; print("policyengine-us tests:", "PASSED" if r == 0 else f"code {r}", flush=True)
sys.exit(bad)
