"""On a GitHub runner: the count of made-up Tennessee families on main and with the change, and the change's two test files on main."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
T = "policyengine_us/tests/policy/baseline/gov/states/tn/dhs/ccap"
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
start = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n"


def count(state):
    code = start + f"sys.argv = ['count', {state!r}]\n" + (F / "count.py").read_text()
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    ends["count " + state] = r.returncode
    print("#####", state, "rc", r.returncode)
    print(r.stdout[-60000:] + (r.stderr[-3000:] if r.returncode else ""), flush=True)


count("NOW")
new = git("rev-parse", "HEAD")
git("checkout", "-q", "-f", "HEAD^1")
count("MAIN")
count("compare")
git("checkout", "-q", new, "--", T)
code = start + f"""import policyengine_us, policyengine_core
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, {T!r}, f) for f in ('tn_ccap.yaml', 'tn_child_care_subsidies.yaml')], {{'verbose': False}}))"""
r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
print("##### the change's two test files on main's code, rc", r.returncode, "(failures are expected)")
print("\n".join(x for x in r.stdout.splitlines() if "FAILED" in x or " passed" in x or " failed" in x or ".yaml" in x)[-6000:], flush=True)
print("SUMMARY of all parts:", ends)
sys.exit(1 if any(ends.values()) else 0)
