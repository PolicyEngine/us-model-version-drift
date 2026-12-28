"""On a GitHub runner: three versions of the model on the same made-up homes, the hand rule, the new test files on main as it is, and the formula check."""
import pathlib, shutil, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(__file__).parent
word = lambda n: (F / n).read_text().split()[0]
run = lambda *a: subprocess.run(a, check=True, capture_output=True, text=True).stdout.strip()
T = {n: f"/w/tree-{n}" for n in ("now", "before", "repair")}
run("git", "init", "-q", T["now"])
for commit in (word("before.txt"), word("now.txt")):
    for tried in range(3):
        if not subprocess.run(["git", "-C", T["now"], "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", commit]).returncode: break
        time.sleep(20)
run("git", "-C", T["now"], "checkout", "-q", word("now.txt"))
run("git", "-C", T["now"], "worktree", "add", "-q", "--detach", T["before"], word("before.txt"))
run("git", "-C", T["now"], "worktree", "add", "-q", "--detach", T["repair"], word("now.txt"))
run("git", "-C", T["repair"], "apply", "--index", str(F / "change.patch"))
print("repair is the commit's tree:", run("git", "-C", T["repair"], "write-tree") == word("tree.txt"), word("head.txt"), "| now", word("now.txt"), "| before", word("before.txt"), flush=True)
run("git", "-C", T["repair"], "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "change")
pathlib.Path("/w/count").mkdir(exist_ok=True)
codes = {}
for pair in (("now", "before"), ("repair",)):   # two at a time, for the memory
    jobs = {n: subprocess.Popen([sys.executable, "-I", "-B", str(F / "worker.py"), T[n], CORE, f"/w/count/{n}.json"], stdout=open(f"/w/count/{n}.log", "w"), stderr=subprocess.STDOUT) for n in pair}
    codes |= {n: j.wait() for n, j in jobs.items()}
for n in T: print("worker", n, "rc", codes[n], open(f"/w/count/{n}.log").read()[-1800:], flush=True)
bad = any(codes.values()) or subprocess.run([sys.executable, "-I", "-B", str(F / "compare.py"), "/w/count"]).returncode
new = run("git", "-C", T["repair"], "diff", "--name-only", "--diff-filter=A", word("now.txt"), "HEAD", "--", "policyengine_us/tests").split()
for f in new: pathlib.Path(T["now"], f).parent.mkdir(parents=True, exist_ok=True); shutil.copy(pathlib.Path(T["repair"], f), pathlib.Path(T["now"], f))
def inside(tree, code): return subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\n" + code], capture_output=True, text=True)
for n in ("now", "repair"):
    p = inside(T[n], f"from policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), {new!r}, {{'verbose': False}}))")
    print(f"\n##### {len(new)} new test files at {n}: rc", p.returncode, "\n".join(l[:230] for l in (p.stdout + p.stderr).splitlines() if l.startswith(("FAILED", "E  ")) or " passed" in l or " failed" in l)[-6000:], flush=True)
p = inside(T["repair"], f"sys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {word('now.txt')!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())")
print("\n##### formula check", (p.stdout + p.stderr)[-2500:]); rc = p.returncode
print("SUMMARY: count rc", int(bool(bad)), "| check-formulas rc", rc, flush=True); sys.exit(1 if bad or rc else 0)
