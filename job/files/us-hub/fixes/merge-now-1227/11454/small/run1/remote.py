"""On a GitHub runner: main, 095419a2ac, dc71ccaf49 and the new commit, each joined with main (trees proven): core's checks, three counts of made-up homes with three hand rules, then the test list at the join."""
import os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(os.environ["PROBEDIR"]); OUT = pathlib.Path("/w/tmp/count"); OUT.mkdir(parents=True, exist_ok=True); word = lambda n: (F / n).read_text().split()[0]; bad = []
def git(tree, *a): return subprocess.run(["git", "-C", tree, "-c", "user.name=t", "-c", "user.email=t@example.org", *a], check=True, capture_output=True, text=True).stdout.strip()
T = {n: f"/w/t-{n}" for n in ("main", "before", "dc71", "new")}; subprocess.run(["git", "init", "-q", T["main"]], check=True)
for tried in range(4):
    if not subprocess.run(["git", "-C", T["main"], "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    time.sleep(20)
git(T["main"], "checkout", "-q", "FETCH_HEAD"); assert git(T["main"], "rev-parse", "HEAD") == word("base")
for n in ("before", "dc71", "new"):
    git(T["main"], "worktree", "add", "-q", "--detach", T[n], "HEAD"); git(T[n], "apply", "--index", str(F / f"{n}.patch")); have = git(T[n], "write-tree"); print(n, word(f"{n}.head"), "joined with main", word("base"), ": is the expected tree:", have == word(f"{n}.tree"), flush=True)
    if have != word(f"{n}.tree"): sys.exit("another tree")
    git(T[n], "commit", "-q", "-m", "change")
py = lambda code: [sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {T['new']!r}]\nos.chdir({T['new']!r})\n" + code]
for w in (["check-formulas"], ["rules", "guard"]):
    r = subprocess.run(py(f"from policyengine_core.scripts.policyengine_command import main\nsys.argv = ['policyengine-core', *{w!r}, '--base-ref', {word('base')!r}]\nsys.exit(main())"), capture_output=True, text=True); print("#####", *w, "exit", r.returncode, "|", *[x for x in (r.stdout + r.stderr).splitlines() if "findings" in x or "passed" in x or "rror" in x][:20], sep="\n", flush=True); bad += [" ".join(w)] * bool(r.returncode)
def workers(script, label, trees):
    failed = []; names = list(trees)
    for some in (names[:3], names[3:]):
        jobs = {n: subprocess.Popen([sys.executable, "-I", "-B", str(F / script), T[n], CORE, n, str(OUT / f"{label}-{trees[n]}.json"), str(F)], stdout=open(OUT / f"{label}-{n}.log", "w"), stderr=subprocess.STDOUT) for n in some}
        failed += [n for n, p in jobs.items() if p.wait()]
    for n in trees: print(f"##### {label} {n}\n" + (OUT / f"{label}-{n}.log").read_text()[-(9000 if n in failed else 7000):], flush=True)
    return [f"{label} {n}" for n in failed]
def compare(script): r = subprocess.run([sys.executable, "-I", "-B", str(F / script), str(OUT), str(F)], capture_output=True, text=True); print(f"########## {script}\n", r.stdout, r.stderr[-3000:], f"\n{script} rc {r.returncode}", flush=True); return [script] * bool(r.returncode)
for script, label, trees, judge in (("worker3.py", "w3", {"main": "main", "dc71": "dc71", "new": "new"}, "compare3.py"), ("worker2.py", "w2", {n: n for n in T}, "compare2.py"), ("worker.py", "w1", {"main": "main", "before": "before", "dc71": "first", "new": "now"}, "compare.py")):
    f = workers(script, label, trees); bad += f or compare(judge)
print("########## TESTS", flush=True); b = os.environ["BATCHFILE"]
r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys, runpy; sys.path[:0] = [{CORE!r}]; sys.argv = [{b!r}]; runpy.run_path({b!r}, run_name='__main__')"]); bad += ["tests"] * bool(r.returncode)
print("SUMMARY of all:", "FAILED " + ", ".join(bad) if bad else "tests passed, three counts ran without problems"); sys.exit(1 if bad else 0)
