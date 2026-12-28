"""On a GitHub runner: fetch a main commit, print the cases, run the YAML cases."""
import os, pathlib, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
base = (F / "base").read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
print("ran at", git("rev-parse", "HEAD"), "core", CORE.rsplit("-", 1)[-1], flush=True)
run = lambda code: subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n" + code]).returncode
bad = run((F / "cases.py").read_text())
shutil.copy(F / "probe.yaml", f"{TREE}/policyengine_us/tests/policy/probe.yaml")
bad2 = run(f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, 'policyengine_us/tests/policy/probe.yaml')], {{'verbose': False}}))""")
print("SUMMARY: cases", bad, "YAML", "FAILED" if bad2 else "passed")
sys.exit(1 if bad or bad2 else 0)
