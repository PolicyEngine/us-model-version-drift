"""Undo each Maine TANF fix in turn and list the YAML cases that then fail. Runs on a GitHub runner."""
import os, pathlib, re, subprocess, sys
import policyengine_us, policyengine_core

REPO = pathlib.Path(policyengine_us.__file__).resolve().parent.parent
CORE = pathlib.Path(policyengine_core.__file__).resolve().parent.parent
V = REPO / "policyengine_us/variables/gov/states/me/dhhs/tanf"
P = REPO / "policyengine_us/parameters/gov/states/me/dhhs/tanf"
T = "policyengine_us/tests/policy/baseline/gov/states/me/dhhs/tanf"
ALLOC = V / "income/deductions/me_tanf_dependent_allocation.py"
RUN = (
    "import sys; sys.path[:0]=[%r, %r]\n"
    "from policyengine_core.tools.test_runner import run_tests\n"
    "from policyengine_us import CountryTaxBenefitSystem\n"
    "sys.exit(run_tests(CountryTaxBenefitSystem(), [%r], {'verbose': False}))\n"
) % (str(CORE), str(REPO), str(REPO / T))
LATE = '(spm_unit("me_tanf_child_only", period) & (str(period.start) >= "2020-10-01"))'
MUTANTS = {
    "0 nothing undone": [],
    "1 chart picked by 'not a child', as before": [(ALLOC, "group_sum(supported & head_or_spouse) > 0", "group_sum(supported & ~child) > 0")],
    "2 chart picked by age 18 or over": [(ALLOC, "group_sum(supported & head_or_spouse) > 0", 'group_sum(supported & person("is_adult", period.this_year)) > 0')],
    "3 payer must not be a dependent child, as before": [(ALLOC, 'payer = member & head_or_spouse & person("is_adult", period.this_year)', "payer = member & ~child & head_or_spouse")],
    "4 allocation not limited to the adult's own income": [(ALLOC, "allocation = min_(need, income)", "allocation = need")],
    "5 federal age limit in the student default, as before": [(V / "me_tanf_is_dependent_child.py", "(np.floor(age) <= limit.non_student)", "(age < parameters(period).gov.hhs.tanf.cash.eligibility.age_limit.student)")],
    "6 regular need before October 2020, as before": [(V / "me_tanf_standard_of_need.py", 'spm_unit("me_tanf_child_only", period)', LATE)],
    "7 regular maximum before October 2020, as before": [(V / "me_tanf_maximum_benefit.py", 'spm_unit("me_tanf_child_only", period)', LATE)],
    "8 regular need in the allocation before October 2020, as before": [(ALLOC, "group_sum(supported & head_or_spouse) > 0", '(group_sum(supported & head_or_spouse) > 0) | (str(period.start) < "2020-10-01")')],
    "9 old regular amounts for October 2019, two people": [
        (P / "standard_of_need/amount.yaml", "2019-10-01: 556", "2019-10-01: 557"),
        (P / "maximum_benefit/amount.yaml", "2019-10-01: 456", "2019-10-01: 457")],
    "10 old amounts for each additional person": [
        (P / "standard_of_need/additional_person.yaml", "2018-10-01: 189\n  2019-10-01: 193\n  2020-06-01: 190\n", "2018-10-01: 187\n  2019-10-01: 191\n"),
        (P / "maximum_benefit/additional_person.yaml", "2017-10-01: 148\n  2018-10-01: 154\n  2019-10-01: 158\n  2020-06-01: 155\n", "2017-10-01: 149\n  2018-10-01: 152\n  2019-10-01: 156\n")],
    "11 no June 2020 step in the regular amounts": [
        (P / "standard_of_need/amount.yaml", "  2020-06-01: 353\n", ""),
        (P / "maximum_benefit/amount.yaml", "  2020-06-01: 289\n", "")],
    "12 no June 2020 step for four children": [(P / "standard_of_need/child_only_amount.yaml", "  2020-06-01: 779\n", "")],
}
only = os.environ.get("ONLY", "")
for name, edits in MUTANTS.items():
    if only and name.split()[0] not in only.split(","):
        continue
    saved = {}
    for path, old, new in edits:
        saved.setdefault(path, path.read_text())
        text = path.read_text()
        assert text.count(old) == 1, (name, path.name, text.count(old))
        path.write_text(text.replace(old, new))
    done = subprocess.run([sys.executable, "-c", RUN], capture_output=True, text=True, cwd="/tmp")
    for path, text in saved.items():
        path.write_text(text)
    lines = (done.stdout + done.stderr).splitlines()
    print(f"== {name}: exit {done.returncode}")
    for line in lines:
        if re.search(r"^(FAILED|ERROR)|\d+ (passed|failed)|^_{2,} .* _{2,}$|Case \d+,|is not equal|differs from|AssertionError", line):
            print("   ", line.replace(str(REPO / T), "")[:230])
    sys.stdout.flush()
