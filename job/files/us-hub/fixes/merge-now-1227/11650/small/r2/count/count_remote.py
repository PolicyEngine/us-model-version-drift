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
tests = f"""import sys, os
sys.path[:0] = [{CORE!r}, {trees['new']!r}]
os.chdir({trees['new']!r})
from importlib.metadata import distributions
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', 'test', 'policyengine_us/tests/policy/baseline/gov/states/ok/dhs/tanf', '-c', 'policyengine_us']
sys.exit(entry.load()())"""
tested = subprocess.Popen([sys.executable, "-I", "-B", "-c", tests], stdout=open(OUT / "tests.log", "w"), stderr=subprocess.STDOUT)
running = {}
for label in ("main", "old", "new"):
    log = OUT / f"{label}.log"
    running[label] = subprocess.Popen([sys.executable, "-I", "-B", str(F / "worker.py"), trees[label], CORE, label, str(OUT / f"{label}.json"), str(F)], stdout=open(log, "w"), stderr=subprocess.STDOUT)
for label, q in running.items():
    q.wait(); text = (OUT / f"{label}.log").read_text(errors="replace")
    print(f"##### {label} rc {q.returncode}\n" + text[-1800 if not q.returncode else -5000:], flush=True)
    if q.returncode: bad.append(label)
tested.wait(); print("##### Oklahoma's TANF test folder at the new commit, rc", tested.returncode, "\n" + (OUT / "tests.log").read_text(errors="replace")[-6000:], flush=True)
if tested.returncode: bad.append("tests")
r = subprocess.run([sys.executable, "-I", "-B", str(F / "compare.py"), str(OUT), str(F)], capture_output=True, text=True)
print(r.stdout, r.stderr[-3000:], flush=True)
print("SUMMARY of the job:", "FAILED " + ", ".join(bad) if bad else "all steps ran", "| comparison rc", r.returncode)
sys.exit(1 if bad or r.returncode else 0)
