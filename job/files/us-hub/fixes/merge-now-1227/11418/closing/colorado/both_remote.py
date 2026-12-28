"""On a GitHub runner: apply a commit's patch to its base, prove the tree, run Colorado's whole test folder and a probe at the commit, then the amounts before the change at the base."""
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
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")


def yaml(where, *paths):
    print("#####", where, *paths, flush=True)
    code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {TREE!r}]
os.chdir({TREE!r})
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, p) for p in {list(paths)!r}], {{'verbose': False}}))"""
    rc = subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
    print("#####", where, "rc", rc, flush=True)
    return rc


P = "policyengine_us/tests/policy/"
bad = []
if yaml("AT HEAD, Colorado folder", *(F / "tests.txt").read_text().split()):
    bad.append("colorado")
shutil.copy(F / "probe.yaml", f"{TREE}/{P}probe_now.yaml")
if yaml("AT HEAD, amounts now", P + "probe_now.yaml"):
    bad.append("now")
os.unlink(f"{TREE}/{P}probe_now.yaml")
git("reset", "-q", "--hard", "FETCH_HEAD")
print("back at", git("rev-parse", "HEAD"), "clean:", not git("status", "--porcelain"), flush=True)
shutil.copy(F / "before.yaml", f"{TREE}/{P}probe_before.yaml")
if yaml("AT BASE, amounts before", P + "probe_before.yaml"):
    bad.append("before")
print("SUMMARY:", "FAILED " + " ".join(bad) if bad else "all three passed")
sys.exit(1 if bad else 0)
