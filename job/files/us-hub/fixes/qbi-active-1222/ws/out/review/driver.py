"""Runs everything for the review in one go. Main is a second checkout of the same commit without the change."""
import os, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
HEAD = HERE.parents[1] / "repo"
CORE = next(p for p in sys.path if "/runtime/core-" in p)
WORK = Path("/w/tmp/trees")
WORK.mkdir(parents=True, exist_ok=True)
V = "policyengine_us/variables/gov/irs/income/taxable_income/deductions/qualified_business_income_deduction/"
T = "policyengine_us/tests/policy/baseline/gov/irs/income/taxable_income/deductions/qbid"
I = "policyengine_us/tests/policy/baseline/gov/irs/integration/qbid.yaml"
changed = subprocess.run(["git", "-C", HEAD, "status", "--short", "-uall"], check=True, capture_output=True, text=True).stdout
print(changed)


def tree(name, edits=(), files=()):
    path = WORK / name
    subprocess.run(["git", "-C", HEAD, "worktree", "add", "-q", "--detach", path, "HEAD"], check=True)
    for file in files:
        shutil.copy(HEAD / file, path / file)
    for file, old, new in edits:
        text = (path / V / file).read_text()
        assert text.count(old) == 1, (name, file, text.count(old))
        (path / V / file).write_text(text.replace(old, new))
    return path


files = [line[3:] for line in changed.splitlines() if line[3:].startswith("policyengine_us/")]
Q, D = "qualified_business_income.py", "qualified_business_income_deduction.py"
main = tree("main")
main_new_tests = tree("main_new_tests", files=[f for f in files if f.endswith(".yaml")])
flag = 'reference = "https://www.law.cornell.edu/uscode/text/26/199A#i"\n    defined_for = "business_is_qualified"\n'
mutants = {
    "no_defined_for": tree("no_defined_for", [(Q, flag, flag.split("\n")[0] + "\n")], files),
    "passive_capped_at_total": tree("passive_capped_at_total", [(Q, "return full - net(non_sstb_gross - passive)", "return full - net(non_sstb_gross - min_(passive, max_(0, non_sstb_gross)))")], files),
    "round_down_to_dollars": tree("round_down_to_dollars", [(D, "np.round(total_qbi, 2)", "np.floor(np.round(total_qbi, 2))")], files),
}
RUN = "import sys,runpy; sys.path[:0]=[%r,%r]; sys.argv=%r; runpy.run_path(sys.argv[0], run_name='__main__')"
YAML = ("import sys; sys.path[:0]=[%r,%r]; import policyengine_us; assert policyengine_us.__file__.startswith(%r), policyengine_us.__file__; "
        "from policyengine_core.tools.test_runner import run_tests; from policyengine_us import CountryTaxBenefitSystem; "
        "sys.exit(run_tests(CountryTaxBenefitSystem(), %r, {'verbose': False}))")
TEST = "import sys; sys.path[:0]=[%r,%r]; import policyengine_us, pytest; assert policyengine_us.__file__.startswith(%r); sys.exit(pytest.main(['-q','-p','no:cacheprovider','--rootdir=%s',*%r]))"


def job(name, code, cwd):
    start = time.time()
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code], cwd=cwd, capture_output=True, text=True)
    text = done.stdout + "\n" + done.stderr
    (HERE / f"log_{name}.txt").write_text(text)
    return f"{name}: rc {done.returncode}, {time.time() - start:.0f} s | " + " | ".join(line for line in text.splitlines()[-400:] if line.startswith(("FAILED", "ERROR", "=")) or "passed" in line or "failed" in line)[-1500:]


def worker(name, path):
    return name, RUN % (CORE, str(path), [str(HERE / "worker.py"), str(path), str(HERE / f"answers_{name}.npz")]), HERE


def yaml(name, path, targets):
    return name, YAML % (CORE, str(path), str(path) + "/", [str(path / t) for t in targets]), path


health = ["test_reference_urls.py", "test_no_concatenated_reference_urls.py", "test_no_group_variables_in_person_adds.py", "test_no_builtin_sum_over_entity_calls.py",
          "test_no_in_place_writes_to_cached_arrays.py", "test_uprating_placement.py", "test_no_engine_time_randomness.py", "test_engine_draw_scan.py", "test_source_conflicts.py"]
C, H = "policyengine_us/tests/core/", "policyengine_us/tests/code_health/"
jobs = [worker("main", main), worker("change", HEAD), yaml("yaml_change", HEAD, [T, I]), yaml("yaml_new_tests_on_main", main_new_tests, [T, I]),
        ("pytest_qbid", TEST % (CORE, str(HEAD), str(HEAD) + "/", HEAD, [str(HEAD / C / "test_qbid_dependents_invariants.py"), str(HEAD / C / "test_qbid_phase_in_invariants.py")]), HEAD),
        ("code_health", TEST % (CORE, str(HEAD), str(HEAD) + "/", HEAD, [str(HEAD / H / h) for h in health]), HEAD),
        *[yaml(f"mutant_{n}", p, [T, I]) for n, p in mutants.items()]]
with ThreadPoolExecutor(3) as pool:
    for line in pool.map(lambda a: job(*a), jobs):
        print(line, flush=True)
for command in (["check"], ["format", "--check"]):
    done = subprocess.run([sys.executable, "-m", "ruff", *command, *[f for f in files if f.endswith(".py")]], cwd=HEAD, capture_output=True, text=True)
    print("ruff", command, done.returncode, (done.stdout + done.stderr).strip()[-300:])
