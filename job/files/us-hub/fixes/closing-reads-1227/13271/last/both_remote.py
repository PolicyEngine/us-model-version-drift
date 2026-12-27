"""On a GitHub runner: run one probe file at a base commit of policyengine-us and again with a change applied."""
import os, pathlib, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
probe = "policyengine_us/tests/policy/probe.yaml"
def go(label):
    print("##### ran at", label, flush=True)
    shutil.copy(F / "probe.yaml", f"{TREE}/{probe}")
    subprocess.run([sys.executable, "-I", "-B", "-c", f"""import os, sys
sys.path[:0] = [{CORE!r}, {TREE!r}]
os.chdir({TREE!r})
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, {probe!r})], {{'verbose': False}}))"""])
    os.remove(f"{TREE}/{probe}")
go("base " + word("base"))
git("apply", "--index", str(F / "change.patch"))
print("tree is the commit's:", git("write-tree") == word("tree.txt"), flush=True)
go("head " + word("head"))
