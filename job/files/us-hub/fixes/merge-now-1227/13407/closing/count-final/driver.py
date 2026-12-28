"""On a GitHub runner: main, the change before its repairs and versions of the repair on the same made-up families, then the rule's test folder and the formula check."""
import os, pathlib, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(__file__).parent
base = (F / "base.txt").read_text().split()[0]
run = lambda *a, **k: subprocess.run(a, check=True, capture_output=True, text=True, **k).stdout.strip()
NAMES = ["main", "before", "now"]; T = {n: f"/w/tree-{n}" for n in NAMES}
run("git", "init", "-q", T["main"])
for tried in range(3):
    if not subprocess.run(["git", "-C", T["main"], "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode: break
    time.sleep(20)
run("git", "-C", T["main"], "checkout", "-q", "FETCH_HEAD")
for n in NAMES[1:]:
    run("git", "-C", T["main"], "worktree", "add", "-q", "--detach", T[n], "FETCH_HEAD")
    run("git", "-C", T[n], "apply", "--index", str(F / f"{n}.patch"))
    print(n, "is the commit's tree:", run("git", "-C", T[n], "write-tree") == (F / f"{n}.tree.txt").read_text().split()[0], (F / "now.head.txt").read_text().strip() if n == "now" else "", flush=True)
    run("git", "-C", T[n], "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "change")
os.makedirs("/w/count", exist_ok=True)
subprocess.run([sys.executable, "-I", "-B", str(F / "check_here.py")])
YEARS = "2026,2020,2024,2021,2023"; waiting, running, codes = list(NAMES), {}, {}
while waiting or running:
    while waiting and len(running) < 3:
        n = waiting.pop(0); running[n] = subprocess.Popen([sys.executable, "-I", "-B", str(F / "worker.py"), T[n], CORE, f"/w/count/{n}.json", YEARS], stdout=open(f"/w/count/{n}.log", "w"), stderr=subprocess.STDOUT)
    for n, j in list(running.items()):
        if j.poll() is not None: codes[n] = j.returncode; del running[n]; print("worker", n, "rc", j.returncode, open(f"/w/count/{n}.log").read()[-900:], flush=True)
    time.sleep(3)
if any(codes.values()): sys.exit(1)
subprocess.run([sys.executable, "-I", "-B", str(F / "compare.py"), "/w/count", ",".join(NAMES)])
for n in ("now",):
    code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {T[n]!r}]\nos.chdir({T[n]!r})\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {base!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
    print("SUMMARY: check-formulas", n, "rc", subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode, flush=True)
