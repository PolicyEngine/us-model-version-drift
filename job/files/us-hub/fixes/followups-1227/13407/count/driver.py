"""On a GitHub runner: main and the change on the same made-up families, the amounts by law, and the formula check."""
import pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(__file__).parent
base = (F / "base.txt").read_text().split()[0]
run = lambda *a, **k: subprocess.run(a, check=True, capture_output=True, text=True, **k).stdout.strip()
T = {n: f"/w/tree-{n}" for n in ("main", "now")}
run("git", "init", "-q", T["main"])
for tried in range(3):
    if not subprocess.run(["git", "-C", T["main"], "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode: break
    time.sleep(20)
run("git", "-C", T["main"], "checkout", "-q", "FETCH_HEAD")
run("git", "-C", T["main"], "worktree", "add", "-q", "--detach", T["now"], "FETCH_HEAD")
run("git", "-C", T["now"], "apply", "--index", str(F / "now.patch"))
print("now is the commit's tree:", run("git", "-C", T["now"], "write-tree") == (F / "now.tree.txt").read_text().split()[0], (F / "now.head.txt").read_text().strip(), "on main", base, flush=True)
run("git", "-C", T["now"], "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "change")
pathlib.Path("/w/count").mkdir(exist_ok=True)
jobs = {n: subprocess.Popen([sys.executable, "-I", "-B", str(F / "worker.py"), T[n], CORE, f"/w/count/{n}.json", "2026,2020,2021,2023,2024"], stdout=open(f"/w/count/{n}.log", "w"), stderr=subprocess.STDOUT) for n in T}
codes = {n: j.wait() for n, j in jobs.items()}
for n in T: print("worker", n, "rc", codes[n], open(f"/w/count/{n}.log").read()[-1500:], flush=True)
bad = any(codes.values())
if not bad: bad = subprocess.run([sys.executable, "-I", "-B", str(F / "compare.py"), "/w/count"]).returncode
code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {T['now']!r}]\nos.chdir({T['now']!r})\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {base!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
rc = subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
print("SUMMARY: count rc", int(bool(bad)), "| check-formulas rc", rc, flush=True); sys.exit(1 if bad or rc else 0)
