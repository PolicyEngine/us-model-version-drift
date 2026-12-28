"""On a GitHub runner: the new commit joined with main, and its test folders, each in a process of its own (one process for all of them ran out of memory)."""
import os, pathlib, re, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["COUNTDIR"]); T = "/w/t-new"; OUT = pathlib.Path("/w/tmp/pieces"); OUT.mkdir(parents=True, exist_ok=True)
word = lambda n: (F / n).read_text().split()[0]
def git(*a): return subprocess.run(["git", "-C", T, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", T], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", T, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD"); git("apply", "--index", str(F / "new.patch")); have = git("write-tree")
print(word("new.head"), "joined with main", word("base"), ": tree", have, "is the expected tree:", have == word("new.tree"), flush=True)
if have != word("new.tree"): sys.exit("another tree")
B = "policyengine_us/tests/policy/baseline/gov/"; C = "policyengine_us/tests/policy/contrib/states/ut/"
inside = lambda d: sorted(d + p.name for p in (pathlib.Path(T) / d).iterdir() if p.is_dir() or p.suffix in (".yaml", ".py"))
snap = [p for p in inside(B + "usda/snap/") if not p.endswith("__init__.py")]
pieces = [("usda/snap/income", [B + "usda/snap/income"]), ("states/ut", [B + "states/ut"]), ("rest of usda/snap", [p for p in snap if not p.endswith("/income")]), ("hhs/tanf", [B + "hhs/tanf"])]
pieces += [("contrib " + p.removeprefix(C), [p]) for p in inside(C)]
python = [p for p in inside("policyengine_us/tests/code_health/") if "/test_" in p and p.endswith(".py")] + [f"policyengine_us/tests/{n}.py" for n in ("core/test_ssi_deeming_calculation_counts", "test_income_concept_parity", "test_state_benefit_railroad_income", "core/test_snap_student_tanf_dependency")]
pieces.append(("Python files", python))
START = f"import os, sys\nsys.path[:0] = [{CORE!r}, {T!r}]\nos.chdir({T!r})\n"
def code(name, files):
    if name == "Python files": return START + f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={T}', *{files!r}]))"
    return START + f"""import policyengine_us, policyengine_core
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({T!r}, p) for p in {files!r}], {{'verbose': False}}))"""
bad, running, begin = [], [], time.time()
def finish():
    q, name, log = next(x for x in running if x[0].poll() is not None); running.remove((q, name, log)); text = pathlib.Path(log).read_text(errors="replace")
    last = [l for l in text.splitlines() if re.search(r"\d+ (passed|failed|error|skipped)", l)][-1:]; print(f"##### {name}: rc {q.returncode}, {time.time() - begin:.0f} s, {last}", flush=True)
    if q.returncode: bad.append(name); print("\n".join(l for l in text.splitlines() if re.search(r"\.(yaml|py) .*F", l))); print(text[-7000:], flush=True)
for name, files in pieces:
    while len(running) == 2:
        if any(x[0].poll() is not None for x in running): finish()
        else: time.sleep(2)
    log = OUT / (re.sub(r"\W+", "-", name) + ".log")
    running.append((subprocess.Popen([sys.executable, "-I", "-B", "-c", code(name, files)], stdout=open(log, "w"), stderr=subprocess.STDOUT), name, log))
while running:
    if any(x[0].poll() is not None for x in running): finish()
    else: time.sleep(2)
print("SUMMARY of the tests:", "FAILED " + ", ".join(bad) if bad else f"all {len(pieces)} pieces passed"); sys.exit(1 if bad else 0)
