"""Run the Maine TANF tests on the earlier versions, and on this version with one rule undone at a time."""
import concurrent.futures, pathlib, queue, re, shutil, subprocess, sys

WS = pathlib.Path(__file__).resolve().parents[2]
REPO = WS / "repo"
assert str(REPO).startswith("/w/"), "runs on the runner only: it edits files"
EARLIER = WS / "out/scripts/before_close.patch"
T = "policyengine_us/tests/policy/baseline/gov/states/me/dhhs/tanf"
V = "policyengine_us/variables/gov/states/me/dhhs/tanf"
P = "policyengine_us/parameters/gov/states/me/dhhs/tanf"
FILES = ["me_tanf.yaml", "me_tanf_standard_of_need.yaml", "me_tanf_child_only.yaml", "me_tanf_dependent_allocation.yaml",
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
    done = subprocess.run([sys.executable, "-B", "-c", head + YAML, str(tree), *[str(tree / T / f) for f in FILES]], capture_output=True, text=True, cwd=tree)
    text = done.stdout + done.stderr
    lines = [f"\n-- {name}: rc {done.returncode} {re.findall(r'^=.*(?:passed|failed).*$', text, re.M)[-1:]}"]
    lines += [f"    {test} | {first[:150]}" for test, first in re.findall(r"Test '(.*?)':\n\s*(.*)", text)]
    lines += ["    " + l[:200] for l in sorted(set(re.findall(r"^E\s+.*(?:Error|not found).*$", text, re.M)))[:4]]
    print("\n".join(lines), flush=True)

def tree_at(name, sha, patch=None):
    tree = WS / "tmp" / f"old-{name}"
    subprocess.run(["git", "-C", str(REPO), "worktree", "add", "-f", "--detach", str(tree), sha], check=True, capture_output=True)
    if patch:
        subprocess.run(["git", "-C", str(tree), "apply", "--whitespace=nowarn", str(patch)], check=True)
    for f in FILES:
        shutil.copy(REPO / T / f, tree / T / f)
        # The earlier versions lack some variables. Drop those lines to reach the amounts.
        known = {p.stem for p in (tree / V).rglob("*.py")}
        path = tree / T / f
        text = path.read_text()
        for v in set(re.findall(r"(?m)^    (me_tanf\w*):", text)) - known:
            text = re.sub(rf"(?m)^    {v}: .*\n", "", text)
        path.write_text(text)
    return tree

A = f"{V}/income/deductions/me_tanf_dependent_allocation.py"
D = f"{V}/me_tanf_is_dependent_child.py"
U = f"{V}/income/unearned/me_tanf_countable_unearned_income.py"
NEED, GRANT = f"{P}/standard_of_need/child_only_amount.yaml", f"{P}/maximum_benefit/child_only_amount.yaml"
MUTANTS = [
    ("no allocation", f"{V}/income/me_tanf_countable_income.py", 'income - spm_unit("me_tanf_dependent_allocation", period)', "income"),
    ("allocate outside the tax unit", A, " & person.tax_unit.any(payer)", ""),
    ("an adult outside the unit allocates", A, "payer = member & ~child & head_or_spouse", "payer = ~child & head_or_spouse"),
    ("any adult allocates", A, "payer = member & ~child & head_or_spouse", "payer = member & ~child"),
    ("no allocation for a spouse", A, "~member & (child | head_or_spouse)", "~member & child"),
    ("allocate for any relative", A, "~member & (child | head_or_spouse)", "~member"),
    ("child-only chart with a spouse", A, "spm_unit.any(supported & ~child),", "False & spm_unit.any(supported),"),
    ("regular chart for children", A, "if p.child_only_chart_available:", "if False:"),
    ("no income limit", A, "min_(need, max_(income, 0))", "need"),
    ("limit ignores child care", A, " - child_care", " - 0 * child_care"),
    ("limit includes child support", A, '- person(\n            "child_support_received", period\n        )', ""),
    ("limit includes the children's income", A, "unearned * payer", "unearned"),
    ("full-time input needed at 18", D, "p.hhs.tanf.cash.eligibility.age_limit.student", "0"),
    ("part-time students count", D, "student = person(\"is_in_secondary_school\", year) & full_time", "student = person(\"is_in_secondary_school\", year)"),
    ("child means under 18 for child support", U, 'person("me_tanf_is_dependent_child", period)', 'person("is_child", period.this_year)'),
    ("drop child support paid to an SSI caretaker", U, "child_support * (member | ~child)", "child_support * member"),
    ("student limit 22", f"{P}/dependent_child_age_limit/student.yaml", "1997-06-12: 21", "1997-06-12: 22"),
    ("student limit 20", f"{P}/dependent_child_age_limit/student.yaml", "1997-06-12: 21", "1997-06-12: 20"),
    ("wrong need, October 2021", NEED, "2021-10-01: 214", "2021-10-01: 215"),
    ("wrong need, October 2022", NEED, "2022-10-01: 224", "2022-10-01: 225"),
    ("wrong grant, October 2023", GRANT, "2023-10-01: 205", "2023-10-01: 206"),
    ("wrong grant, October 2024", GRANT, "2024-10-01: 254", "2024-10-01: 255"),
    ("child-only without a removed adult", f"{V}/me_tanf_child_only.py", "return spm_unit.any(adult & ~member) & ~spm_unit.any(adult & member)", "return ~spm_unit.any(adult & member)"),
]
for name, file, old, new in MUTANTS:
    assert (REPO / file).read_text().count(old) == 1, (name, (REPO / file).read_text().count(old))

main = tree_at("main", "20a2bd7f49e1b1bd34532465a792040caa2ce311")
earlier = tree_at("earlier", "HEAD", EARLIER)
second = WS / "tmp" / "second"
shutil.copytree(REPO, second, ignore=shutil.ignore_patterns(".git"))
trees = queue.Queue()
for tree in (REPO, second):
    trees.put(tree)
def undo(mutant):
    name, file, old, new = mutant
    tree = trees.get()
    path = tree / file
    text = path.read_text()
    try:
        path.write_text(text.replace(old, new))
        tests("undo: " + name, tree)
    finally:
        path.write_text(text)
        trees.put(tree)
with concurrent.futures.ThreadPoolExecutor(2) as pool:
    list(pool.map(lambda job: tests(*job), [("this version", REPO), ("main", main), ("before these fixes", earlier)]))
    list(pool.map(undo, MUTANTS))
