"""On a GitHub runner: the count of made-up families on main and with the change joined, Idaho's test files and the formula check."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
ends = {}
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
git("apply", "--index", str(F / "change.patch"))
print("ran at head", word("head"), "tree is the commit's tree:", git("write-tree") == word("tree.txt"), flush=True)
git("-c", "user.name=check", "-c", "user.email=check@example.com", "commit", "-q", "--no-verify", "-m", "change")


def run(label, code, last=60000):
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n" + code], capture_output=True, text=True)
    ends[label] = r.returncode
    print("#####", label, "rc", r.returncode)
    print(r.stdout[-last:] + (r.stderr[-3000:] if r.returncode else ""), flush=True)


sweep = lambda state: run("sweep " + state, f"sys.argv = ['sweep', {state!r}]\n" + (F / "sweep.py").read_text())
sweep("NOW")
yaml = [f"{TREE}/policyengine_us/tests/policy/baseline/gov/states/id/dhw"]
run("Idaho's YAML files", f"""import policyengine_us
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), {yaml!r}, {{'verbose': False}}))""", 1500)
py = ["policyengine_us/tests/core/test_ssi_deeming_calculation_counts.py", "policyengine_us/tests/test_income_concept_parity.py", "policyengine_us/tests/test_state_benefit_railroad_income.py", "policyengine_us/tests/code_health"]
run("Python tests", f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir={TREE}', *{[p for p in py if (pathlib.Path(TREE) / p).exists()]!r}]))", 1500)
run("formula check", f"""from importlib.metadata import distributions
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {git("rev-parse", "HEAD^1")!r}]
sys.exit(entry.load()())""", 2500)
git("checkout", "-q", "-f", "HEAD^1")
sweep("MAIN")
sweep("compare")
print("SUMMARY of all parts:", ends)
sys.exit(1 if any(ends.values()) else 0)
