"""On a GitHub runner: the commit's tree, then the same tree with one line changed. Runs the program's folder and probe.yaml on both."""
import os, pathlib, shutil, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD"); git("apply", "--index", str(F / "change.patch"))
have = git("write-tree"); print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"): sys.exit("another tree")
shutil.copy(F / "probe.yaml", f"{TREE}/policyengine_us/tests/policy/probe.yaml")
files = (F / "tests.txt").read_text().split() + ["policyengine_us/tests/policy/probe.yaml"]
def tests(label):
    print("#####", label, flush=True)
    code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {TREE!r}]
os.chdir({TREE!r})
import policyengine_us
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, p) for p in {files!r}], {{'verbose': False}}))"""
    return subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
a = tests("the commit as it is")
p = pathlib.Path(TREE) / "policyengine_us/variables/gov/states/il/idor/scretd/il_scretd_deferral_amount.py"
old = '        filer = ~person("is_tax_unit_dependent", period)\n'
new = '        filer = ~person("is_tax_unit_dependent", period) | person(\n            "il_scretd_age_eligible", period\n        )\n'
text = p.read_text(); assert text.count(old) == 1
p.write_text(text.replace(old, new))
b = tests("the commit with one line changed")
print("SUMMARY: as it is", a, "| with the line", b)
