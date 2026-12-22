"""Run the new Maine TANF tests on the older versions and on the fixed version with one rule undone at a time."""
import os, pathlib, re, shutil, subprocess, sys

WS = pathlib.Path(__file__).resolve().parents[2]
REPO = WS / "repo"
assert str(REPO).startswith("/w/"), "runs on the runner only: it edits files"
T = "policyengine_us/tests/policy/baseline/gov/states/me/dhhs/tanf"
V = "policyengine_us/variables/gov/states/me/dhhs/tanf"
P = "policyengine_us/parameters/gov/states/me/dhhs/tanf"
FILES = ["me_tanf.yaml", "me_tanf_standard_of_need.yaml", "me_tanf_child_only.yaml",
         "me_tanf_countable_unearned_income.yaml", "me_tanf_earned_income_after_disregard_person.yaml"]
YAML = r'''
import sys
sys.path.insert(0, sys.argv[1])
import policyengine_us
assert policyengine_us.__file__.startswith(sys.argv[1])
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), sys.argv[2:], {"verbose": False}))
'''
def tests(name, tree):
    head = "import sys; sys.path[:0]=%r\n" % [p for p in sys.path if "core-" in p]
    done = subprocess.run([sys.executable, "-B", "-c", head + YAML, str(tree), *[str(tree / T / f) for f in FILES]], capture_output=True, text=True)
    text = done.stdout + done.stderr
    print(f"\n-- {name}: rc {done.returncode}", re.findall(r"^=.*(?:passed|failed).*$", text, re.M)[-1:], flush=True)
    for test, first in re.findall(r"Test '(.*?)':\n\s*(.*)", text):
        print("   ", test, "|", first[:150])
    for line in sorted(set(re.findall(r"^E\s+.*(?:Error|not found).*$", text, re.M)))[:4]:
        print("   ", line[:200])
tests("fixed", REPO)
ONLY = os.environ.get("ONLY", "")
for name, sha in () if ONLY else (("main", "20a2bd7f49e1b1bd34532465a792040caa2ce311"), ("reviewed", "HEAD")):
    tree = WS / "tmp" / f"old-{name}"
    subprocess.run(["git", "-C", str(REPO), "worktree", "add", "-f", "--detach", str(tree), sha], check=True, capture_output=True)
    for f in FILES:
        shutil.copy(REPO / T / f, tree / T / f)
    # The older versions lack three variables, so drop those lines to reach the amounts.
    for f in FILES:
        path = tree / T / f
        if f in ("me_tanf.yaml",):
            path.write_text(re.sub(r"(?m)^    me_tanf_(assistance_unit_size|child_only): .*\n", "", path.read_text()))
    tests(name, tree)
MUTANTS = [
    ("count an SSI recipient's earnings", f"{V}/income/earned/me_tanf_earned_income_after_disregard_person.py", 'defined_for = "me_tanf_is_assistance_unit_member"', "defined_for = StateCode.ME"),
    ("count an SSI recipient's unearned income", f"{V}/income/unearned/me_tanf_countable_unearned_income.py", "where(member, gross_unearned, counted_child_support)", "gross_unearned"),
    ("drop child support paid to an SSI caretaker", f"{V}/income/unearned/me_tanf_countable_unearned_income.py", "child_support * (member | ~is_child)", "child_support * member"),
    ("count the support of a child on SSI", f"{V}/income/unearned/me_tanf_countable_unearned_income.py", "child_support * (member | ~is_child)", "child_support * 1"),
    ("student limit 22", f"{P}/dependent_child_age_limit/student.yaml", "1997-06-12: 21", "1997-06-12: 22"),
    ("student limit 20", f"{P}/dependent_child_age_limit/student.yaml", "1997-06-12: 21", "1997-06-12: 20"),
    ("part-time students count", f"{V}/me_tanf_child_only.py", "full_time_secondary = person(\"is_in_secondary_school\", year) & person(\n            \"is_full_time_student\", year\n        )", "full_time_secondary = person(\"is_in_secondary_school\", year)"),
    ("child-only chart from October 2021", f"{P}/child_only_chart_available.yaml", "2020-10-01: true", "2021-10-01: true"),
    ("child-only without a removed adult", f"{V}/me_tanf_child_only.py", "return spm_unit.any(adult & ~member) & ~spm_unit.any(adult & member)", "return ~spm_unit.any(adult & member)"),
    ("child-only whenever an adult leaves", f"{V}/me_tanf_child_only.py", "return spm_unit.any(adult & ~member) & ~spm_unit.any(adult & member)", "return spm_unit.any(adult & ~member)"),
    ("ignore reported SSI", f"{V}/me_tanf_is_assistance_unit_member.py", ' | person("receives_ssi", period)', ""),
    ("ignore the SSI amount", f"{V}/me_tanf_is_assistance_unit_member.py", '(person("ssi", period) > 0) | ', ""),
    ("no guard for an empty unit, need", f"{V}/me_tanf_standard_of_need.py", "return where(unit_size > 0, base_amount + incremental, 0)", "return base_amount + incremental"),
    ("no guard for an empty unit, grant", f"{V}/me_tanf_maximum_benefit.py", "return where(unit_size > 0, base_amount + incremental, 0)", "return base_amount + incremental"),
]
for name, file, old, new in MUTANTS:
    if ONLY not in name:
        continue
    path = REPO / file
    text = path.read_text()
    assert text.count(old) == 1, (name, text.count(old))
    path.write_text(text.replace(old, new))
    try:
        tests("undo: " + name, REPO)
    finally:
        path.write_text(text)
