"""On a GitHub runner: apply a local commit's patch to its base and prove the tree; work out the example homes on both; run core's formula check and rules guard against the base; run the listed test files.
The Python tests run in a copy of the tree beside the rest, so that the whole takes less time."""
import os, pathlib, re, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE, MAIN, PY = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree", "/w/main-tree", "/w/python-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
subprocess.run(["cp", "-a", TREE, MAIN], check=True)
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
git("-c", "user.name=check", "-c", "user.email=check@example.com", "commit", "-q", "-m", "change")
print("ran at head", word("head"), "against", git("rev-parse", "HEAD^1"), flush=True)
subprocess.run(["cp", "-a", TREE, PY], check=True)
start = lambda tree: f"import os, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\n"
tests = (F / "tests.txt").read_text().split()
missing = [t for t in tests if not (pathlib.Path(TREE) / t).exists()]
print("named but not there:", missing, flush=True)
python = lambda t: t.endswith(".py") or t.endswith("/code_health")
yaml, py = [t for t in tests if not python(t) and t not in missing], [t for t in tests if python(t) and t not in missing]
# Not beside main's homes: two model loads at a time are enough.
homes = (F / "homes.py").read_text()
def show(label, tree):
    return subprocess.run([sys.executable, "-I", "-B", "-c", start(tree) + f"sys.argv = ['homes', {label!r}]\n" + homes]).returncode
log = open("/w/python-tests.log", "w")
beside = subprocess.Popen([sys.executable, "-I", "-B", "-c", start(PY) + f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--disable-warnings', '--rootdir={PY}', *{py!r}]))"], stdout=log, stderr=subprocess.STDOUT)
bad = show("MAIN", MAIN)
bad |= show("NOW", TREE)
failed = []
for command in (["check-formulas"], ["rules", "guard"]):
    code = start(TREE) + f"""from importlib.metadata import distributions
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', *{command!r}, '--base-ref', {word('base')!r}]
sys.exit(entry.load()())"""
    result = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    print("#####", " ".join(command), "rc", result.returncode)
    print((result.stdout + result.stderr)[-3000:], flush=True)
    if result.returncode:
        failed.append(command[0])
code = start(TREE) + f"""import policyengine_us, policyengine_core
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, p) for p in {yaml!r}], {{'verbose': False}}))"""
rc = subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
print("YAML files and folders", len(yaml), "rc", rc, flush=True)
if rc:
    failed.append("yaml")
rc = beside.wait()
text = pathlib.Path("/w/python-tests.log").read_text()
print("##### Python tests rc", rc, "\n" + re.sub(r"(?m)^\.+ *\[ *\d+%\]\n", "", text)[-5000:], flush=True)
if rc:
    failed.append("python tests")
print("SUMMARY:", "FAILED " + " ".join(failed) if failed else "check-formulas, rules guard, YAML and Python tests passed", "| homes", "FAILED" if bad else "ran")
sys.exit(1 if bad or failed else 0)
