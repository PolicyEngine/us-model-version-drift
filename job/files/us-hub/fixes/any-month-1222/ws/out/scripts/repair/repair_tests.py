"""The change's tests: existing files, the new cases on main, and each changed line put back or broken once."""
import pathlib, shutil, subprocess, sys, time

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from repair_lib import BASE, OUT, REPO, TMP, changed, child, git, main_tree

main_tree()
OUT.mkdir(parents=True, exist_ok=True)
names = [line[3:] for line in git("status", "--porcelain", "-uall").splitlines() if line.strip()]
names = [n for n in names if n.startswith(("policyengine_us/", "changelog.d/"))]
rules = [p.rsplit("/", 1)[1][:-3] for p in changed()]
print(len(names), "files changed,", len(rules), "rules", rules, flush=True)
V, T = "policyengine_us/variables/gov/", "policyengine_us/tests/policy/baseline/gov/"
HEALTH = "policyengine_us/tests/code_health/test_monthly_boolean_add.py"

yaml_run = TMP / "yaml_run.py"
yaml_run.write_text("import sys\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\n"
                    "sys.exit(run_tests(CountryTaxBenefitSystem(), sys.argv[1:], {'verbose': False}))\n")
py_run = TMP / "py_run.py"
py_run.write_text("import sys, gc, pytest\nimport policyengine_us\ngc.collect(); gc.freeze()\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--durations=5', *sys.argv[1:]]))\n")

LIS = V + "hhs/medicare/part_d/low_income_subsidy/part_d_lis_deemed_eligible.py"
HI, NY = V + "states/hi/dhs/liheap/", V + "states/ny/otda/heap/eligibility/"
FCC = V + "fcc/"
one = [('["ssi", "receives_ssi"])', None)]


def december(path, *starts):
    """Every any_month call in the file becomes the yearly add it replaced."""
    return [(path, start, None) for start in (starts or ("any_month(",))]


SETS = {
    # Literal lists: the code-health test names each file put back.
    "literal": ([(p, "any_month(", "zero_or(") for p in (
        LIS, V + "states/az/tax/income/credits/property_tax_credit/az_property_tax_credit_eligible.py",
        V + "states/dc/tax/income/subtractions/dc_disabled_exclusion_subtraction.py", V + "states/ct/dss/ceap/eligibility/ct_ceap_categorically_eligible.py",
        V + "states/dc/doee/liheap/dc_liheap_eligible.py", V + "states/id/dhw/liheap/eligibility/id_liheap_income_eligible.py",
        V + "states/in/ihcda/eap/in_eap.py", V + "states/la/lhc/liheap/la_liheap_matrix_amount.py", V + "states/nm/hca/liheap/nm_liheap.py")], [HEALTH]),
    "lists-1": ([
        (FCC + "lifeline/is_lifeline_eligible.py", "non_tribal_lifeline_programs = any_month(", "non_tribal_lifeline_programs = zero_or("),
        (FCC + "acp/is_acp_eligible.py", "categorically_eligible = any_month(\n            spm_unit, period, fcc.acp", "categorically_eligible = zero_or(\n            spm_unit, period, fcc.acp"),
        (V + "ed/pell_grant/efc/pell_grant_simplified_formula_applies.py", "any_month(", "zero_or("),
        (V + "states/ca/cpuc/care/eligibility/ca_care_categorically_eligible.py", "any_month(", "zero_or("),
        (V + "states/ca/calepa/carb/cvrp/is_ca_cvrp_increased_rebate_eligible.py", "any_month(", "zero_or("),
        (V + "states/il/dceo/ihwap/eligibility/il_ihwap_categorically_eligible.py", "any_month(", "zero_or("),
        (HI + "hi_liheap_disabled_member.py", "add(person, june, [source])", "add(person, period, [source])"),
        (HI + "hi_liheap_eligible.py", 'person("ssi", june)', 'person("ssi", period)'),
        (NY + "ny_heap_categorically_eligible.py", 'person("ssi", period.first_month)', 'person("ssi", period)'),
        (NY + "ny_heap_is_excluded_person.py", 'person("ssi", period.first_month)', 'person("ssi", period)'),
    ], "yaml"),
    "lists-2": ([
        (FCC + "lifeline/is_lifeline_eligible.py", "        tribal_lifeline_programs = any_month(", "        tribal_lifeline_programs = zero_or("),
        (FCC + "acp/is_acp_eligible.py", "non_tribal_lifeline_programs = any_month(", "non_tribal_lifeline_programs = zero_or("),
        (HI + "hi_liheap_eligible.py", 'person("receives_ssi", june)', 'person("receives_ssi", period)'),
        (NY + "ny_heap_categorically_eligible.py", '"receives_ssi", period.first_month', '"receives_ssi", period'),
        (NY + "ny_heap_is_excluded_person.py", '"receives_ssi", period.first_month', '"receives_ssi", period'),
    ], "yaml"),
    "lists-3": ([(FCC + "acp/is_acp_eligible.py", "        tribal_lifeline_programs = any_month(", "        tribal_lifeline_programs = zero_or(")], "yaml"),
    "helper-december": ([("policyengine_us/tools/general.py", "for month in period.get_subperiods(MONTH):\n        applies", "for month in period.get_subperiods(MONTH)[-1:]:\n        applies")], "yaml"),
    "helper-overwrites": ([("policyengine_us/tools/general.py", "applies |= add(", "applies = add(")], "yaml"),
    "helper-no-amounts": ([("policyengine_us/tools/general.py", "applies = add(entity, period, others) > 0", "applies = add(entity, period, []) > 0")], "yaml"),
    "health-new": ([(HEALTH, '        ("nm_cdcc_eligible", "receives_tanf"),\n', "")], [HEALTH]),
    "health-gone": ([(HEALTH, '        ("nm_cdcc_eligible", "receives_tanf"),\n', '        ("nm_cdcc_eligible", "receives_tanf"),\n        ("nm_cdcc_eligible", "receives_wic"),\n')], [HEALTH]),
}
YAML = [n for n in names if n.endswith(".yaml")]


def tree(label):
    """A copy of main with the change."""
    path = TMP / f"tree-{label}"
    git("worktree", "add", "--detach", str(path), "HEAD")
    for name in names:
        (path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / name, path / name)
    return path


grep = git("grep", "-lwE", "(" + "|".join(rules) + ")", "--", "policyengine_us/tests/*.yaml").split()
folders = [T + d for d in ("states/hi/dhs/liheap", "states/ny/otda/heap", "fcc", "ed/pell_grant", "states/ca/cpuc/care", "states/ca/calepa/carb/cvrp", "states/il/dceo/ihwap", "hhs/medicare/part_d")]
yaml = sorted(set(grep) | set(YAML) | {str(p.relative_to(REPO)) for d in folders for p in (REPO / d).rglob("*.yaml")})
python = [p for p in git("grep", "-lwE", "(" + "|".join(rules) + "|any_month)", "--", "policyengine_us/tests/*.py").split() if "/code_health/" not in p]
python = sorted(set(python) | {T + "fcc/test_vectorization.py"})
print(len(yaml), "YAML files,", len(python), "Python files", python, flush=True)
jobs = [(f"yaml-{k}", REPO, yaml_run, [REPO / p for p in yaml[k::6]]) for k in range(6)]
jobs.append(("python", REPO, py_run, [f"--rootdir={REPO}", *[REPO / p for p in python]]))
jobs.append(("code-health", REPO, py_run, [f"--rootdir={REPO}", REPO / "policyengine_us/tests/code_health"]))
copies = TMP / "new-yaml"
copies.mkdir()
for p in YAML:
    shutil.copy(REPO / p, copies)
jobs.append(("new-cases-on-main", BASE, yaml_run, sorted(copies.glob("*.yaml"))))
for label, (edits, tests) in SETS.items():
    path = tree(label)
    general = path / "policyengine_us/tools/general.py"
    general.write_text(general.read_text().replace("def any_month(", "def zero_or(entity, period, programs):\n    return add(entity, period, programs) > 0\n\n\ndef any_month(", 1))
    for file, old, new in edits:
        text = (path / file).read_text()
        assert text.count(old) == 1, (label, file, old, text.count(old))
        new = "add(" if new == "zero_or(" and label == "literal" else new
        (path / file).write_text(text.replace(old, new))
    if tests == "yaml":
        jobs.append((f"broken-{label}", path, yaml_run, [path / p for p in YAML]))
    else:
        jobs.append((f"broken-{label}", path, py_run, [f"--rootdir={path}", *[path / p for p in tests]]))
print(len(jobs), "jobs", flush=True)
running, waiting, codes = [], list(jobs), {}
while running or waiting:
    while waiting and len(running) < 3:
        name, where, script, args = waiting.pop(0)
        running.append((child(where, script, *args, log=OUT / f"{name}.log"), name, time.time()))
    for item in [r for r in running if r[0].poll() is not None]:
        codes[item[1]] = (item[0].returncode, round(time.time() - item[2]))
        running.remove(item)
        print(item[1], "exit", *codes[item[1]], "s", flush=True)
    time.sleep(1)
for name, *_ in jobs:
    text = (OUT / f"{name}.log").read_text(errors="replace")
    keep = [line for line in text.splitlines() if line.startswith(("FAILED", "ERROR", "E ")) or " passed" in line or " failed" in line]
    print(f"\n===== {name} exit {codes[name]}\n" + "\n".join(line[:600] for line in keep[:60]))
    if codes[name][0] and not name.startswith(("broken", "new-cases")):
        print(text[-3000:])
