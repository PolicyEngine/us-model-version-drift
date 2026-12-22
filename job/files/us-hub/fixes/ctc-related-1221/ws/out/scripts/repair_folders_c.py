# Run the test folders this change can reach, one process per folder, one at a time. This is part 3 of 4.
import concurrent.futures, os, pathlib, re, subprocess, sys

WS = pathlib.Path(__file__).resolve().parents[2]
REPO = WS / "repo"
CORE = next(p for p in sys.path if "runtime/core" in p)
T = REPO / "policyengine_us/tests"
B, C = T / "policy/baseline", T / "policy/contrib"
YAML = "import sys; sys.path[:0]=sys.argv[1:3]; from policyengine_core.tools.test_runner import run_tests; from policyengine_us import CountryTaxBenefitSystem; sys.exit(run_tests(CountryTaxBenefitSystem(), sys.argv[3:], {'verbose': False}))"
PY = "import sys; sys.path[:0]=sys.argv[1:3]; import pytest; sys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', *sys.argv[3:]]))"
PART = 2
irs = sorted(p for p in (B / "gov/irs/credits").iterdir() if p.is_dir() or p.suffix == ".yaml")
groups = [
    [*irs, B / "household/demographic", B / "household/tax_unit"],
    [B / f"gov/states/{s}/tax" for s in "ny nc ut id md al".split()] + [B / "gov/states/mt/dhs/tanf", B / "gov/territories/pr/tax"],
    [B / f"gov/states/{s}/tax" for s in "me ok co nj nm mo or il mt".split()],
    [C / "congress/afa", C / "congress/american_family_act_with_baby_bonus.yaml", C / "ctc", *[C / f"states/{s}" for s in "mt ut ny id or".split()]],
]
folders = groups[PART]
jobs = [("yaml", f) for f in folders if f.exists()]
print("not there:", [str(f.relative_to(T)) for f in folders if not f.exists()])
if PART == 3:
    health = "no_add_variable_in_reforms no_concatenated_reference_urls known_dead_reference_urls reference_urls non_refundable_credit_downstream_consumers core_public_equivalents no_in_place_writes_to_cached_arrays no_builtin_sum_over_entity_calls no_group_variables_in_person_adds no_exhaustive_parameter_dependencies partner_contract_rule structural_reform_check_years".split()
    jobs.append(("py", *[T / f"code_health/test_{n}.py" for n in health], T / "code_health/variable_names.py"))
    jobs.append(("py", *sorted((C / "congress/afa").glob("*.py")), *sorted((C / "congress").glob("test_*.py"))))
    jobs.append(("py", *sorted((C / "states").glob("test_*.py")), *[p for s in ("mt", "ut") for p in sorted((C / f"states/{s}").rglob("test_*.py"))]))
    jobs.append(("py", *sorted(T.glob("test_ctc_*.py")), T / "test_federal_credit_limit_order.py", T / "test_pinned_branch_credit_dependents.py", T / "test_system_import.py", T / "test_formulas_do_not_write_into_cached_arrays.py"))


def go(job):
    kind, *paths = job
    paths = [str(p) for p in paths if p.exists()]
    if not paths:
        return job, 0, "nothing"
    done = subprocess.run([sys.executable, "-B", "-c", YAML if kind == "yaml" else PY, CORE, str(REPO), *paths], capture_output=True, text=True, cwd=REPO)
    return job, done.returncode, done.stdout + done.stderr


worst = 0
with concurrent.futures.ThreadPoolExecutor(1) as pool:
    for job, code, text in pool.map(go, jobs):
        name = " ".join(str(p.relative_to(T)) for p in job[1:])
        last = [line for line in text.splitlines() if re.search(r"\d+ (passed|failed|error)|no tests ran", line)]
        print(f"rc {code} | {name[:200]} | {last[-1] if last else text[-300:]}", flush=True)
        if code:
            worst = 1
            print("\n".join(line[:300] for line in text.splitlines() if re.match(r"(FAILED|ERROR|E  )", line))[:4000] or text[-3000:], flush=True)
sys.exit(worst)
