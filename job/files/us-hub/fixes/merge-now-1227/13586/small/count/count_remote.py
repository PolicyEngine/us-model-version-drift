"""On a GitHub runner: main, the earlier commit and the new commit (both joined with main), core's formula check, and the comparison of made-up homes."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["COUNTDIR"])
OUT = pathlib.Path("/w/tmp/count"); OUT.mkdir(parents=True, exist_ok=True)
word = lambda n: (F / n).read_text().split()[0]
def git(tree, *a): return subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
MAIN = "/w/t-main"
subprocess.run(["git", "init", "-q", MAIN], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    time.sleep(20)
git(MAIN, "checkout", "-q", "FETCH_HEAD")
trees = {"main": MAIN}
for name in ("earlier", "new"):
    trees[name] = f"/w/t-{name}"
    git(MAIN, "worktree", "add", "-q", "--detach", trees[name], "HEAD")
    git(trees[name], "apply", "--index", str(F / f"{name}.patch"))
    have = git(trees[name], "write-tree")
    print(name, word(f"{name}.head"), "joined with main: tree", have, "is the expected tree:", have == word(f"{name}.tree"), flush=True)
    if have != word(f"{name}.tree"): sys.exit("another tree")
    git(trees[name], "-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "change")
bad = []
code = f"""import sys, os
sys.path[:0] = [{CORE!r}, {trees['new']!r}]
os.chdir({trees['new']!r})
from importlib.metadata import distributions
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {word('base')!r}]
sys.exit(entry.load()())"""
r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
print("##### check-formulas against main, rc", r.returncode); print((r.stdout + r.stderr)[-2500:], flush=True)
if r.returncode: bad.append("check-formulas")
running = []
def finish():
    q, label, log = running.pop(0); q.wait(); text = pathlib.Path(log).read_text(errors="replace")
    print(f"##### {label} rc {q.returncode}\n" + text[-6000:], flush=True)
    if q.returncode: bad.append(label)
for label in ("main", "earlier", "new"):
    if len(running) == 2: finish()
    log = OUT / f"{label}.log"
    q = subprocess.Popen([sys.executable, "-I", "-B", str(F / "worker.py"), trees[label], CORE, label, str(OUT / f"count-{label}.json"), str(F)], stdout=open(log, "w"), stderr=subprocess.STDOUT)
    running.append((q, label, log))
while running: finish()
rc = 1
if not set(bad) & {"main", "earlier", "new"}:
    r = subprocess.run([sys.executable, "-I", "-B", str(F / "compare.py"), str(OUT), str(F)], capture_output=True, text=True); rc = r.returncode
    print("##### comparison"); print(r.stdout[-60000:], r.stderr[-3000:], flush=True)
names = [f"policyengine_us/tests/policy/baseline/gov/states/az/{n}" for n in ("hhs/tanf", "des/liheap")]
code = f"""import sys, os
sys.path[:0] = [{CORE!r}, {trees['new']!r}]
os.chdir({trees['new']!r})
import policyengine_us, policyengine_core
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({trees['new']!r}, p) for p in {names!r}], {{'verbose': False}}))"""
r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
print("##### test cases of Arizona's cash and energy aid at the new commit, rc", r.returncode); print((r.stdout + r.stderr)[-3500:], flush=True)
if r.returncode: bad.append("test cases")
print("SUMMARY of the job:", "FAILED " + ", ".join(bad) if bad else "all steps ran", "| comparison rc", rc)
sys.exit(1 if bad or rc else 0)
