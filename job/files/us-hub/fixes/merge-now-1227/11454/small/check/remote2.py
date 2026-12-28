"""On a GitHub runner: main, 095419a2ac, dc71ccaf49 and two trial repairs of its helper (all on main): the checker's own homes, limits, years, neighbors; then core's formula check and the program's folder at the commit and at the first trial repair."""
import os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(os.environ["PROBEDIR"]); OUT = pathlib.Path("/w/tmp/check"); OUT.mkdir(parents=True, exist_ok=True); word = lambda n: (F / n).read_text().split()[0]
def git(tree, *a): return subprocess.run(["git", "-C", tree, "-c", "user.name=t", "-c", "user.email=t@example.org", *a], check=True, capture_output=True, text=True).stdout.strip()
T = {n: f"/w/t-{n}" for n in ("main", "before", "now", "fix1", "fix2")}; subprocess.run(["git", "init", "-q", T["main"]], check=True)
for tried in range(4):
    if not subprocess.run(["git", "-C", T["main"], "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    time.sleep(20)
git(T["main"], "checkout", "-q", "FETCH_HEAD"); assert git(T["main"], "rev-parse", "HEAD") == word("base")
P = "policyengine_us/variables/gov/states/ma/eec/ccfa/ma_ccfa_countable_income_person.py"
A = "        own_dependent = candidate & dependent[member] & same_return\n"; B = "        own_dependent |= candidate & same_return & dependent & ~dependent[member]\n"; C = "    others = dependents + where(young_parent, other_filers, 0)\n"
for n in ("before", "now", "fix1", "fix2"):
    git(T["main"], "worktree", "add", "-q", "--detach", T[n], "HEAD"); git(T[n], "apply", "--index", str(F / ("before.patch" if n == "before" else "change.patch")))
    if n[:3] == "fix":
        f = pathlib.Path(T[n]) / P; s = f.read_text(); assert s.count(A) == 1 and s.count(C) == 1; s = s.replace(A, A + B); s = s.replace(C, "    others = dependents + other_filers\n") if n == "fix2" else s; f.write_text(s)
    else: print(n, "formula file is the commit's:", git(T[n], "hash-object", P) == word(n + ".blob"), "| files changed", len(git(T[n], "diff", "--cached", "--name-only").split()), flush=True)
    git(T[n], "add", "-A"); git(T[n], "commit", "-q", "-m", "change")
jobs = {n: subprocess.Popen([sys.executable, "-I", "-B", str(F / "worker2.py"), t, CORE, n, str(OUT / f"{n}.json"), str(F)], stdout=open(OUT / f"{n}.log", "w"), stderr=subprocess.STDOUT) for n, t in list(T.items())[:3]}
bad = [n for n, p in jobs.items() if p.wait()]
jobs = {n: subprocess.Popen([sys.executable, "-I", "-B", str(F / "worker2.py"), T[n], CORE, n, str(OUT / f"{n}.json"), str(F)], stdout=open(OUT / f"{n}.log", "w"), stderr=subprocess.STDOUT) for n in ("fix1", "fix2")}
bad += [n for n, p in jobs.items() if p.wait()]
for n in T: print(f"##### {n}\n" + (OUT / f"{n}.log").read_text()[-(16000 if n in bad else 14000):], flush=True)
if not bad: r = subprocess.run([sys.executable, "-I", "-B", str(F / "compare2.py"), str(OUT), str(F)], capture_output=True, text=True); print(r.stdout, r.stderr[-3000:], flush=True); bad += ["compare"] * bool(r.returncode)
for n in ("now", "fix1", "fix2"):
    code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {T[n]!r}]\nos.chdir({T[n]!r})\nimport policyengine_us\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(os.getcwd(), 'policyengine_us/tests/policy/baseline/gov/states/ma/eec/ccfa')], {{'verbose': False}}))"
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True); t = (r.stdout + r.stderr).splitlines(); print(f"##### CCFA folder at {n}: exit {r.returncode}", *[x[:300] for x in t if "passed" in x or x.startswith(("FAILED", "E  "))][-14:], sep="\n", flush=True); bad += [f"tests {n}"] * bool(r.returncode and n == "now")
print("SUMMARY", "FAILED " + ", ".join(bad) if bad else "everything ran"); sys.exit(1 if bad else 0)
