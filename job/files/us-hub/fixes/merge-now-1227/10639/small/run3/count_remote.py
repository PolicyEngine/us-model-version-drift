"""On a GitHub runner: main, the earlier commit and the new commit (both joined with main): core's formula check, the count of made-up homes, the new case and the uprating test on the earlier commit, and the tests of the other programmes on the join."""
import os, pathlib, re, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["COUNTDIR"])
OUT = pathlib.Path("/w/tmp/count"); OUT.mkdir(parents=True, exist_ok=True)
B = "policyengine_us/tests/policy/baseline"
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
def yaml(tree, names): return python(tree, f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({tree!r}, n) for n in {names!r}], {{'verbose': False}}))""")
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
if not [b for b in bad if b.startswith("count")]:
    r = subprocess.run([sys.executable, "-I", "-B", str(F / "compare.py"), str(OUT), str(F)], capture_output=True, text=True)
    print("##### comparison, rc", r.returncode); print((r.stdout + r.stderr)[-60000:], flush=True)
    if r.returncode: bad.append("comparison")
CASE = f"{B}/gov/local/ca/oc/general_relief/resources/ca_oc_general_relief_countable_vehicle_value.yaml"
shutil.copy(f"{trees['new']}/{CASE}", f"{trees['earlier']}/{CASE}")
r = yaml(trees["earlier"], [CASE])
print("##### the new case on the earlier commit (it should fail there), rc", r.returncode)
print("\n".join(l[:240] for l in r.stdout.splitlines() if re.search(r"FAILED|passed|failed|^E ", l))[-2500:], flush=True)
for label in ("earlier", "new"):
    r = python(trees[label], "import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', 'policyengine_us/tests/core/test_pre_first_modeled_year_uprated_inputs.py']))")
    print(f"##### test_pre_first_modeled_year_uprated_inputs.py on {label} (in_oc should fail on the earlier commit), rc", r.returncode); print("\n".join(l[:300] for l in r.stdout.splitlines()[-8:]), flush=True)
    if label == "new" and r.returncode: bad.append("uprating test")
r = python(MAIN, "import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', 'policyengine_us/tests/policy/baseline/parameters/test_uprating_extensions.py', '-k', 'test_retirement_contribution_limits_include_latest_explicit_irs_values']))")
print("##### the one test that failed in the first run, on main without the change (it needs the survey file, which this machine can't fetch), rc", r.returncode); print("\n".join(l[:300] for l in r.stdout.splitlines()[-4:]), flush=True)
CORE_TESTS = """core/test_ssi_deeming_calculation_counts.py test_income_concept_parity.py test_state_benefit_railroad_income.py core/test_co_oap_invariants.py core/test_ssi_spousal_deeming_invariants.py
unit/test_meets_limit_with_share.py unit/test_round_to_cents_properties.py core/test_vectorized_reductions.py""".split()
r = python(trees["new"], f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', *{['policyengine_us/tests/' + t for t in CORE_TESTS]!r}]))")
print("##### the core tests on the join with main, rc", r.returncode); print("\n".join(l[:300] for l in r.stdout.splitlines() if re.search(r"FAILED|ERROR|passed|failed", l))[-3000:], flush=True)
if r.returncode: bad.append("core tests")
SETS = {"the programmes of the change": """gov/local/ca gov/states/ca/cdss/capi gov/states/co gov/states/wi/dcf/works gov/hhs/medicaid gov/hhs/medicare/savings_programs gov/hhs/tanf/non_cash gov/ssa/ssi gov/states/ct/dss/ssp gov/states/ia/hhs/ssa
gov/states/il/dhs/aabd gov/states/in/fssa/tanf gov/states/mn/dhs/msa gov/states/mo/dss/tanf gov/states/ms/dom/hmw gov/states/nh/dhhs/ssp gov/states/tn/dhs/ff gov/states/tx/tanf gov/states/va/dars/ag gov/states/wa/dshs/tanf""",
 "partner files, SNAP and what main changed since": """gov/usda/snap/eligibility gov/usda/snap/integration.yaml partners/analytics_coverage/edge_cases/state/ca partners/analytics_coverage/edge_cases/state/co partners/analytics_coverage/edge_cases/state/il
partners/analytics_coverage/edge_cases/state/tx partners/analytics_coverage/edge_cases/state/wa partners/analytics_coverage/signatures/ca.yaml partners/analytics_coverage/signatures/co.yaml partners/my_friend_ben/2024.yaml partners/my_friend_ben/2025.yaml
gov/states/nc/ncdhhs/tanf gov/states/nd/dhs/tanf gov/states/oh/dcy/ccap gov/states/ia/hhs/cca gov/states/in/ihcda/eap gov/states/mn/dcyf/ccap gov/states/tn/dhs/ccap gov/states/or/delc/erdc gov/states/nj/dol/unemployment_insurance"""}
for label, names in SETS.items():
    names = [f"{B}/{p}" for p in names.split()]; gone = [n for n in names if not (pathlib.Path(trees["new"]) / n).exists()]
    if gone: print("not there:", gone); bad.append("missing test folder")
    r = yaml(trees["new"], names)
    print(f"##### {label}, on the join with main, rc", r.returncode, "\n" + "\n".join(l[:240] for l in r.stdout.splitlines() if re.search(r"FAILED|ERROR|passed|failed", l))[-3000:], flush=True)
    if r.returncode: print(r.stderr[-1500:], flush=True); bad.append(label)
print("SUMMARY of the count job:", "FAILED " + ", ".join(bad) if bad else "all steps passed")
sys.exit(1 if bad else 0)
