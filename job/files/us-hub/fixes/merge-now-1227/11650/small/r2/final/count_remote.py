"""On a GitHub runner: main, the earlier commit and the new commit (both joined with main), core's formula check, and the comparison of made-up homes."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
OUT = pathlib.Path("/w/tmp/count"); OUT.mkdir(parents=True, exist_ok=True)
word = lambda n: (F / n).read_text().split()[0]
def git(tree, *a): return subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
MAIN = "/w/t-main"
subprocess.run(["git", "init", "-q", MAIN], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git(MAIN, "checkout", "-q", "FETCH_HEAD")
trees = {"main": MAIN}
for name in ("old", "new"):
    trees[name] = f"/w/t-{name}"
    git(MAIN, "worktree", "add", "-q", "--detach", trees[name], "HEAD")
    git(trees[name], "apply", "--index", str(F / f"{name}.patch"))
    have = git(trees[name], "write-tree")
    print(name, "joined with main: tree", have, "is the expected tree:", have == word(f"{name}.tree"), flush=True)
    if have != word(f"{name}.tree"): sys.exit("another tree")
    git(trees[name], "-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "change")
bad = []
for command in (["check-formulas"], ["rules", "guard"]):
    code = f"""import sys, os
sys.path[:0] = [{CORE!r}, {trees['new']!r}]
os.chdir({trees['new']!r})
from importlib.metadata import distributions
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', *{command!r}, '--base-ref', {word('base')!r}]
sys.exit(entry.load()())"""
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    print("#####", " ".join(command), "against main, rc", r.returncode); print((r.stdout + r.stderr)[-2500:], flush=True)
    if r.returncode: bad.append(command[0])
running = {}
for label in ("main", "old", "new"):
    log = OUT / f"{label}.log"
    running[label] = subprocess.Popen([sys.executable, "-I", "-B", str(F / "worker.py"), trees[label], CORE, label, str(OUT / f"{label}.json"), str(F)], stdout=open(log, "w"), stderr=subprocess.STDOUT)
for label, q in running.items():
    q.wait(); text = (OUT / f"{label}.log").read_text(errors="replace")
    print(f"##### {label} rc {q.returncode}\n" + text[-1800 if not q.returncode else -5000:], flush=True)
    if q.returncode: bad.append(label)
r = subprocess.run([sys.executable, "-I", "-B", str(F / "compare.py"), str(OUT), str(F)], capture_output=True, text=True)
print(r.stdout, r.stderr[-3000:], flush=True)
# The tests, one after another, once the calculations are over.
TREE = trees["new"]
start = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n"
files = [f for f in (F / "tests.txt").read_text().split() if (pathlib.Path(TREE) / f).exists()]
missing = [f for f in (F / "tests.txt").read_text().split() if f not in files]
yaml, py = [f for f in files if not f.endswith(".py")], [f for f in files if f.endswith(".py")]
print("#####", len(yaml), "YAML files or folders,", len(py), "Python test files, not there:", missing, flush=True)
code = {"YAML tests": f"""import policyengine_us, policyengine_core
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, p) for p in {yaml!r}], {{'verbose': False}}))""",
        "Python tests": f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir={TREE}', *{py!r}]))"}
for name, c in code.items():
    q = subprocess.run([sys.executable, "-I", "-B", "-c", start + c], capture_output=True, text=True)
    text = q.stdout + q.stderr
    print("#####", name, "rc", q.returncode, "|", [l for l in text.splitlines() if " passed" in l or " failed" in l][-2:], flush=True)
    if q.returncode: bad.append(name); print(text[-6000:], flush=True)
print("SUMMARY of the job:", "FAILED " + ", ".join(bad) if bad else "all steps ran", "| comparison rc", r.returncode)
sys.exit(1 if bad or r.returncode else 0)
