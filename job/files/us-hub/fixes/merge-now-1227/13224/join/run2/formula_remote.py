"""On a GitHub runner: apply a commit's patch to its base, prove the tree, then run core's rules guard and formula check against the base commit, and Florida's DCF tests with the probe."""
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
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
git("-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "change")
bad = []
for command in (["check-formulas"], ["rules", "guard"]):
    code = f"""import sys, os
sys.path[:0] = [{CORE!r}, {TREE!r}]
os.chdir({TREE!r})
from importlib.metadata import distributions, version
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
print('core', next(d.version for d in distributions(path=[{CORE!r}]) if d.metadata['Name'].replace('_', '-').lower() == 'policyengine-core'))
sys.argv = ['policyengine-core', *{command!r}, '--base-ref', {word('base')!r}]
sys.exit(entry.load()())"""
    result = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    print("#####", " ".join(command), "rc", result.returncode)
    print((result.stdout + result.stderr)[-5000:], flush=True)
    if result.returncode:
        bad.append(command[0])
import shutil
shutil.copy(F / "probe.yaml", f"{TREE}/policyengine_us/tests/policy/probe.yaml")
paths = ["policyengine_us/tests/policy/baseline/gov/states/fl/dcf", "policyengine_us/tests/policy/probe.yaml"]
code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {TREE!r}]
os.chdir({TREE!r})
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, p) for p in {paths!r}], {{'verbose': False}}))"""
if subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode:
    bad.append("yaml")
print("SUMMARY:", "FAILED " + " ".join(bad) if bad else "formula check, rules guard and YAML passed")
sys.exit(1 if bad else 0)
