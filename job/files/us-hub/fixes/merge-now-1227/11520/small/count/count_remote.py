"""On a GitHub runner: main, the earlier commit and the new commit (both joined with main), core's formula check, the count of made-up homes, and the new cases on the earlier formula."""
import os, pathlib, re, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["COUNTDIR"])
OUT = pathlib.Path("/w/tmp/count"); OUT.mkdir(parents=True, exist_ok=True)
T = "policyengine_us/tests/policy/baseline/gov/states/ma/eec/ccfa"
word = lambda n: (F / n).read_text().split()[0]
def git(tree, *a): return subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
MAIN = "/w/t-main"
subprocess.run(["git", "init", "-q", MAIN], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git(MAIN, "checkout", "-q", "FETCH_HEAD")
print("main", git(MAIN, "rev-parse", "HEAD"), "version", re.search(r'(?m)^version = "(.+)"', (pathlib.Path(MAIN) / "pyproject.toml").read_text())[1], "core", CORE.rsplit("-", 1)[1], flush=True)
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
def python(tree, code, **k): return subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys, os\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\n" + code], capture_output=True, text=True, **k)
for command in (["check-formulas"], ["rules", "guard"]):
    r = python(trees["new"], f"""from importlib.metadata import distributions
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', *{command!r}, '--base-ref', {word('base')!r}]
sys.exit(entry.load()())""")
    print("#####", " ".join(command), "against main, rc", r.returncode); print((r.stdout + r.stderr)[-2500:], flush=True)
    if r.returncode: bad.append(command[0])
running = []
def finish():
    q, label, log = running.pop(0)
    q.wait(); print(f"##### {label} rc {q.returncode}\n" + pathlib.Path(log).read_text(errors="replace")[-5000:], flush=True)
    if q.returncode: bad.append(f"count {label}")
for label in ("main", "earlier", "new"):
    if len(running) == 2: finish()
    log = OUT / f"{label}.log"
    running.append((subprocess.Popen([sys.executable, "-I", "-B", str(F / "worker.py"), trees[label], CORE, label, str(OUT / f"{label}.json"), str(F)], stdout=open(log, "w"), stderr=subprocess.STDOUT), label, log))
while running: finish()
if not bad:
    r = subprocess.run([sys.executable, "-I", "-B", str(F / "compare.py"), str(OUT), str(F)], capture_output=True, text=True)
    print("##### comparison, rc", r.returncode); print((r.stdout + r.stderr)[-60000:], flush=True)
    if r.returncode: bad.append("comparison")
PROGRAM = ["policyengine_us/tests/policy/baseline/gov/states/ma/eec", "policyengine_us/tests/policy/baseline/gov/hhs/ccdf", "policyengine_us/tests/policy/baseline/partners/analytics_coverage/edge_cases/state/ma",
           "policyengine_us/tests/policy/baseline/partners/analytics_coverage/signatures/ma.yaml"]
r = python(trees["new"], f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({trees['new']!r}, n) for n in {PROGRAM!r}], {{'verbose': False}}))""")
print("##### the programme's tests on the join with main, rc", r.returncode, "\n" + "\n".join(r.stdout.splitlines()[-4:])[-1500:], flush=True)
if r.returncode: bad.append("programme's tests")
for name in ("ma_ccfa.yaml", "copay/ma_ccfa_total_copay.yaml"): shutil.copy(f"{trees['new']}/{T}/{name}", f"{trees['earlier']}/{T}/{name}")
r = python(trees["earlier"], f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({trees['earlier']!r}, {T!r}, n) for n in ('ma_ccfa.yaml', 'copay/ma_ccfa_total_copay.yaml')], {{'verbose': False}}))""")
print("##### the new cases on the formula of the earlier commit (two of the three should fail), rc", r.returncode)
print("\n".join(l[:240] for l in r.stdout.splitlines() if re.search(r"FAILED|passed|failed|^E .*(?:differs|expected|Test)", l))[-4000:], flush=True)
print("SUMMARY of the count job:", "FAILED " + ", ".join(bad) if bad else "all steps passed")
sys.exit(1 if bad else 0)
