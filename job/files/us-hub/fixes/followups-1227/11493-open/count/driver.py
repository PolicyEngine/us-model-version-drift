"""On a GitHub runner: main and the change on the same made-up homes, the new cases on main, the formula check, the change together with another open change, and two measurements of the larger repair."""
import os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(__file__).parent
word = lambda n: (F / n).read_text().split()[0]
run = lambda *a: subprocess.run(a, check=True, capture_output=True, text=True).stdout.strip()
T = {n: f"/w/tree-{n}" for n in ("main", "change", "union", "whole")}; base = word("base.txt")
run("git", "init", "-q", T["main"])
for tried in range(3):
    if not subprocess.run(["git", "-C", T["main"], "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode: break
    time.sleep(20)
run("git", "-C", T["main"], "checkout", "-q", base)
for n in ("change", "union", "whole"):
    run("git", "-C", T["main"], "worktree", "add", "-q", "--detach", T[n], base); run("git", "-C", T[n], "apply", "--index", str(F / f"{n}.patch"))
    print(n, "is the right tree:", run("git", "-C", T[n], "write-tree") == word(f"{n}-tree.txt"), flush=True)
    run("git", "-C", T[n], "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "change")
print("main", base, "| change", word("head.txt"), flush=True)
def inside(n, code): return subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {T[n]!r}]\nos.chdir({T[n]!r})\n" + code], capture_output=True, text=True)
def cases(n, *paths):
    p = inside(n, f"from policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), {list(paths)!r}, {{'verbose': False}}))")
    print(f"\n##### {n}, {len(paths)} paths: rc", p.returncode, "\n" + "\n".join(l[:260] for l in (p.stdout + p.stderr).splitlines() if l.startswith(("FAILED", "E  ")) or " passed" in l or " failed" in l)[-5000:], flush=True); return p.returncode
def formulas(n):
    p = inside(n, f"sys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {base!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())")
    print(f"\n##### formula check, {n}: rc", p.returncode, "\n" + (p.stdout + p.stderr)[-3500:], flush=True); return p.returncode
check = formulas("change"); formulas("whole")
VA = "policyengine_us/tests/policy/baseline/gov/states/va/dss/tanf"; earned = VA + "/income/va_tanf_countable_earned_income.yaml"; tests = VA + "/eligibility/va_tanf_income_eligibility.yaml"
run("git", "-C", T["whole"], "checkout", base, "--", "policyengine_us/tests"); cases("whole", VA)   # main's own cases with the larger repair
own = pathlib.Path(T["main"], earned).read_text(); pathlib.Path(T["main"], earned).write_text(pathlib.Path(T["change"], earned).read_text()); cases("main", earned); pathlib.Path(T["main"], earned).write_text(own)
union = cases("union", VA)
p = inside("union", "import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', 'policyengine_us/tests/core/test_va_tanf_entered_child_counts.py', 'policyengine_us/tests/code_health/test_source_conflicts.py']))"); print("\n##### union, Python: rc", p.returncode, p.stdout[-700:], flush=True)
pathlib.Path("/w/count").mkdir(exist_ok=True)
jobs = {n: subprocess.Popen([sys.executable, "-I", "-B", str(F / "worker.py"), T[n], CORE, f"/w/count/{n}.json"], stdout=open(f"/w/count/{n}.log", "w"), stderr=subprocess.STDOUT) for n in ("main", "change")}
codes = {n: j.wait() for n, j in jobs.items()}
for n in codes: print("\n##### worker", n, "rc", codes[n], open(f"/w/count/{n}.log").read()[-3000:], flush=True)
bad = any(codes.values()) or subprocess.run([sys.executable, "-I", "-B", str(F / "compare.py"), "/w/count"]).returncode
print("SUMMARY: count rc", int(bool(bad)), "| check-formulas rc", check, "| with the other change: YAML rc", union, "Python rc", p.returncode, flush=True); sys.exit(1 if bad or check or union or p.returncode else 0)
