"""On a GitHub runner: apply a local commit's patch to its base, prove the tree, and run the core's formula check and rules guard against the base; work out a few homes on both."""
import os, pathlib, subprocess, sys, time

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
homes = (F / "homes.py").read_text()
def show(label):
    code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = ['homes', {label!r}]\n" + homes
    return subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
bad = show("MAIN")
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
git("-c", "user.name=check", "-c", "user.email=check@example.com", "commit", "-q", "-m", "change")
print("ran at head", word("head"), "against", git("rev-parse", "HEAD^1"), flush=True)
failed = []
for command in (["check-formulas"], ["rules", "guard"]):
    code = f"""import sys, os
sys.path[:0] = [{CORE!r}, {TREE!r}]
os.chdir({TREE!r})
from importlib.metadata import distributions
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', *{command!r}, '--base-ref', {word('base')!r}]
sys.exit(entry.load()())"""
    result = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    print("#####", " ".join(command), "rc", result.returncode)
    print((result.stdout + result.stderr)[-4000:], flush=True)
    if result.returncode:
        failed.append(command[0])
bad |= show("NOW")
tests = (F / "tests.txt").read_text().split()
python = lambda t: t.endswith(".py") or t.endswith("/code_health")
yaml, py = [t for t in tests if not python(t)], [t for t in tests if python(t)]
for t in yaml:   # one file at a time, so that one failure doesn't hide the next file's
    code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {TREE!r}]
os.chdir({TREE!r})
import policyengine_us, policyengine_core
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, {t!r})], {{'verbose': False}}))"""
    rc = subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
    print("YAMLFILE", t, "rc", rc, flush=True)
    if rc:
        failed.append(t.rsplit("/", 1)[-1])
code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nimport pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir={TREE}', *{py!r}]))"
if py and subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode:
    failed.append("python tests")
print("SUMMARY:", "FAILED " + " ".join(failed) if failed else "check-formulas and rules guard passed", "| homes", "FAILED" if bad else "ran")
sys.exit(1 if bad or failed else 0)
