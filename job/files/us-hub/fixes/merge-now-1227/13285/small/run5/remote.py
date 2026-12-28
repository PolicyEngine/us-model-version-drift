"""On a GitHub runner: main, the pull request at c82898e59f and the new commit (both joined with main, trees proven): the test files at the new commit, core's checks, and made-up homes against a hand rule."""
import os, pathlib, re, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"]); OUT = pathlib.Path("/w/tmp/count"); OUT.mkdir(parents=True, exist_ok=True)
word = lambda n: (F / n).read_text().split()[0]
def git(tree, *a): return subprocess.run(["git", "-C", tree, "-c", "user.name=t", "-c", "user.email=t@example.org", *a], check=True, capture_output=True, text=True).stdout.strip()
TREES = {"main": "/w/t-main", "before": "/w/t-before", "prior": "/w/t-prior", "now": "/w/t-now"}; MAIN = TREES["main"]
subprocess.run(["git", "init", "-q", MAIN], check=True)
for tried in range(4):
    if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    time.sleep(20)
git(MAIN, "checkout", "-q", "FETCH_HEAD"); assert git(MAIN, "rev-parse", "HEAD") == word("base")
for name in ("before", "prior", "now"):
    git(MAIN, "worktree", "add", "-q", "--detach", TREES[name], "HEAD"); git(TREES[name], "apply", "--index", str(F / f"{name}.patch"))
    have = git(TREES[name], "write-tree"); print(name, word(f"{name}.head"), "joined with main", word("base"), ": is the expected tree:", have == word(f"{name}.tree"), flush=True)
    if have != word(f"{name}.tree"): sys.exit("another tree")
    git(TREES[name], "commit", "-q", "-m", "change")
bad, NOW = [], TREES["now"]; code_head = lambda tree: f"import os, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\n"
YAML = "import policyengine_us\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(os.getcwd(), p) for p in {!r}], {{'verbose': False}}))"
running = []
def launch(name, args): log = OUT / f"log{len(list(OUT.glob('log*')))}"; running.append((name, subprocess.Popen(args, stdout=open(log, "w"), stderr=subprocess.STDOUT), log, time.time()))
def finish():
    while True:
        for item in running:
            name, p, log, t = item
            if p.poll() is not None:
                running.remove(item); text = log.read_text(errors="replace"); last = next((x for x in reversed(text.splitlines()) if re.search(r"\b\d+ (passed|failed|error)", x)), "")
                print(f"##### {name}: exit {p.returncode}, {last}, {time.time() - t:.0f} s", flush=True)
                if p.returncode: bad.append(name); print("\n".join(x for x in text.splitlines() if re.match(r"(FAILED|ERROR|E  )", x))[:6000], "\n", text[-5000:], flush=True)
                elif not last: print(text[-1800:], flush=True)
                return
        time.sleep(3)
def lane(jobs, width):
    for name, args in jobs:
        while len(running) >= width: finish()
        launch(name, args)
    while running: finish()
py = lambda code, tree=NOW: [sys.executable, "-I", "-B", "-c", code_head(tree) + code]
B = "policyengine_us/tests/policy/baseline/"; S = B + "gov/usda/snap/"; root = sorted(str(p.relative_to(NOW)) for p in (pathlib.Path(NOW) / S).glob("*.yaml")); half = sorted(str(p.relative_to(NOW)) for p in (pathlib.Path(NOW) / S / "eligibility").iterdir() if p.name not in ("student", "work_requirements") and p.suffix != ".py")
P = B + "partners/analytics_coverage/"; partner = [P + "edge_cases/federal/nutrition/snap", P + "edge_cases/federal/cash/tanf", P + "signatures", B + "partners/amplifi", B + "partners/my_friend_ben/2025.yaml"]
sets = {"SNAP students and work rules": [S + "eligibility/student", S + "eligibility/work_requirements"], "other SNAP eligibility": half, "SNAP costs and its own files": [S + "costs", *root], "SNAP income": [S + "income"], "Arkansas DHS, federal TANF, Medicaid pass-through": [B + "gov/states/ar/dhs", B + "gov/hhs/tanf", B + "gov/hhs/medicaid/eligibility/medicaid_community_engagement_pass_through_eligible.yaml"], "partner files": partner}
missing = [p for v in sets.values() for p in v if not (pathlib.Path(NOW) / p).exists()]; print("missing test paths:", missing, flush=True)
U = "policyengine_us/tests/"; health = sorted(str(p.relative_to(NOW)) for p in (pathlib.Path(NOW) / U / "code_health").glob("test_*.py"))
other = [U + "core/test_ssi_deeming_calculation_counts.py", U + "test_income_concept_parity.py", U + "test_state_benefit_railroad_income.py", U + "core/test_snap_student_tanf_dependency.py", U + "core/test_snap_state_cash_assistance_invariants.py", U + "core/test_snap_neighbor_utility_entries.py", U + "test_snap_abawd_waived_counties.py"]
pytest = lambda files: f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={NOW}', *{files!r}]))"
jobs = [("policyengine-core " + " ".join(w), py(f"from policyengine_core.scripts.policyengine_command import main\nsys.argv = ['policyengine-core', *{w!r}, '--base-ref', {word('base')!r}]\nsys.exit(main())")) for w in (["check-formulas"], ["rules", "guard"])]
jobs += [("tests: " + k, py(YAML.format([p for p in v if p not in missing]))) for k, v in sets.items()] + [("Python tests of the engine and SNAP", py(pytest(other))), ("code health", py(pytest(health)))]
lane([(f"homes at {n}", [sys.executable, "-I", "-B", str(F / "worker.py"), t, CORE, n, str(OUT / f"{n}.json"), str(F)]) for n, t in TREES.items() if n != "prior"], 2)
lane([(f"probe at {n}", [sys.executable, "-I", "-B", str(F / "probe.py"), t, CORE, n, str(OUT / f"probe-{n}.json")]) for n, t in TREES.items()], 2)
q = subprocess.run([sys.executable, "-I", "-B", str(F / "probe_compare.py"), str(OUT)], capture_output=True, text=True); print(q.stdout, q.stderr[-3000:], flush=True)
lane([(f"clock at {n}", [sys.executable, "-I", "-B", str(F / "worker.py"), t, CORE, n, str(OUT / f"{n}-clock.json"), str(F), "clock"]) for n, t in TREES.items() if n != "prior"], 1)
r = subprocess.run([sys.executable, "-I", "-B", str(F / "compare.py"), str(OUT), str(F)], capture_output=True, text=True); print(r.stdout, r.stderr[-3000:], flush=True)
lane(jobs, 2)
print("SUMMARY of the job:", "FAILED " + ", ".join(bad) if bad else "all steps ran and passed", "| comparison rc", r.returncode, "| probe rc", q.returncode)
sys.exit(1 if bad or r.returncode or q.returncode else 0)
