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
for name in ("earlier", "new"):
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
old = "/w/old-model"
r = subprocess.run(["uv", "pip", "install", "-q", "--python", sys.executable, "--no-deps", "--target", old, "policyengine-us==2.276.19"], capture_output=True, text=True)
print("policyengine-us 2.276.19 from PyPI: rc", r.returncode, r.stderr[-300:], flush=True)
trees["old"] = old
jobs = [("main", "count"), ("earlier", "count"), ("new", "count"), ("old", "years"), ("main", "years"), ("earlier", "years"), ("new", "years")]
running = []
def finish():
    q, label, mode, log = running.pop(0)
    q.wait(); text = pathlib.Path(log).read_text(errors="replace")
    print(f"##### {label} {mode} rc {q.returncode}\n" + text[-1500 if not q.returncode else -5000:], flush=True)
    if q.returncode: bad.append(f"{label} {mode}")
for label, mode in jobs:
    if len(running) == 2: finish()
    log = OUT / f"{mode}-{label}.log"
    q = subprocess.Popen([sys.executable, "-I", "-B", str(F / "worker.py"), trees[label], CORE, label, mode, str(OUT / f"{mode}-{label}.json"), str(F)], stdout=open(log, "w"), stderr=subprocess.STDOUT)
    running.append((q, label, mode, log))
while running: finish()
r = subprocess.run([sys.executable, "-I", "-B", str(F / "compare.py"), str(OUT), str(F)], capture_output=True, text=True)
print(r.stdout, r.stderr[-3000:], flush=True)
print("SUMMARY of the job:", "FAILED " + ", ".join(bad) if bad else "all steps ran", "| comparison rc", r.returncode)
sys.exit(1 if bad or r.returncode else 0)
