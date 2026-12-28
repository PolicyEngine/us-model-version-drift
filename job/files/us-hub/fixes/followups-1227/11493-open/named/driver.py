"""On a GitHub runner: the named homes on main and on the change."""
import pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(__file__).parent
word = lambda n: (F / n).read_text().split()[0]; run = lambda *a: subprocess.run(a, check=True, capture_output=True, text=True).stdout.strip()
T = {"main": "/w/tree-main", "change": "/w/tree-change"}; base = word("base.txt"); run("git", "init", "-q", T["main"])
for tried in range(3):
    if not subprocess.run(["git", "-C", T["main"], "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode: break
    time.sleep(20)
run("git", "-C", T["main"], "checkout", "-q", base); run("git", "-C", T["main"], "worktree", "add", "-q", "--detach", T["change"], base); run("git", "-C", T["change"], "apply", "--index", str(F / "change.patch"))
print("change is the commit's tree:", run("git", "-C", T["change"], "write-tree") == word("change-tree.txt"), word("head.txt"), "| main", base, flush=True)
jobs = {n: subprocess.Popen([sys.executable, "-I", "-B", str(F / "named.py"), T[n], CORE], stdout=open(f"/w/{n}.log", "w"), stderr=subprocess.STDOUT) for n in T}; codes = {n: j.wait() for n, j in jobs.items()}
for n in T: print("\n#####", n, "rc", codes[n], "\n" + open(f"/w/{n}.log").read()[-9000:], flush=True)
print("SUMMARY: rc", codes); sys.exit(1 if any(codes.values()) else 0)
