# Run the changed YAML tests on the new code, on the pull request's head, and on two sets of deliberate breaks.
import pathlib, re, shutil, subprocess, sys

WS = pathlib.Path(__file__).resolve().parents[2]
REPO = WS / "repo"
CORE = next(p for p in sys.path if "runtime/core" in p)
T = "policyengine_us/tests/policy/"
FILES = [
    T + "baseline/gov/irs/credits/ctc/maximum/ctc_qualifying_child_ignoring_filer_identification.yaml",
    T + "baseline/gov/states/ut/tax/income/credits/ut_ctc.yaml",
    T + "contrib/states/ut/ctc/ut_ctc_reform.yaml",
    T + "contrib/states/mt/ctc/mt_ctc.yaml",
    T + "contrib/congress/afa/afa_other_dependent_credit.yaml",
    T + "contrib/congress/american_family_act_with_baby_bonus.yaml",
]
REFORMS = FILES[3:]
V = "policyengine_us/variables/"
R = "policyengine_us/reforms/"
AFA = R + "congress/afa/afa_other_dependent_credit.py"
DEL = R + "congress/delauro/american_family_act.py"
MT = R + "states/mt/ctc/mt_ctc.py"
UT = V + "gov/states/ut/tax/income/credits/child_tax_credit/ut_ctc_potential.py"
UTR = R + "states/ut/ctc/ut_ctc_reform.py"
RUN = (
    "import os,sys; sys.path[:0]=[sys.argv[1],sys.argv[2]]; import policyengine_us; "
    "assert policyengine_us.__file__.startswith(sys.argv[2]), policyengine_us.__file__; "
    "from policyengine_core.tools.test_runner import run_tests; from policyengine_us import CountryTaxBenefitSystem; "
    "sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(sys.argv[2], p) for p in sys.argv[3:]], {'verbose': False}))"
)


def swap(tree, path, old, new):
    text = (tree / path).read_text()
    assert text.count(old) == 1, (path, text.count(old), old)
    (tree / path).write_text(text.replace(old, new))


def head_code(tree):
    changed = subprocess.run(["git", "-C", REPO, "diff", "--name-only", "HEAD"], check=True, capture_output=True, text=True).stdout.split()
    for path in changed:
        if path.endswith(".py"):
            (tree / path).write_text(subprocess.run(["git", "-C", REPO, "show", f"HEAD:{path}"], check=True, capture_output=True, text=True).stdout)


def breaks_one(tree):
    swap(tree, AFA, "def formula_2025(person, period, parameters):\n            return meets", "def formula(person, period, parameters):\n            return meets")
    swap(tree, DEL, "if p.baby_bonus > 0:", "if True:")
    swap(tree, MT, "return is_dependent & (is_ctc_age_child | is_17) & filer_has_tin", "return (is_ctc_age_child | is_17) & filer_has_tin")
    swap(tree, UT, "eligible_child = child & ut_child_age_eligible", "eligible_child = child")
    swap(tree, UTR, "return tax_unit.sum(child & ut_child_age_eligible)", "return tax_unit.sum(ut_child_age_eligible)")


def breaks_two(tree):
    swap(tree, AFA, '        defined_for = "is_tax_unit_dependent"\n', "")
    # Remove the test only from the amount for 2021's rules, not from the count.
    swap(tree, DEL, "            self.update_variable(ctc_qualifying_child_ignoring_filer_identification)\n", "")
    swap(tree, DEL, 'defined_for = "ctc_qualifying_child"', 'defined_for = "is_tax_unit_dependent"')
    swap(tree, MT, "(is_ctc_age_child | is_17)", "is_ctc_age_child")
    swap(tree, UT, 'child = person("ut_qualifying_dependent", period)', 'child = person("is_tax_unit_dependent", period)')
    swap(tree, UTR, 'child = person("ut_qualifying_dependent", period)', 'child = person("is_tax_unit_dependent", period)')


worst = 0
for label, change, files in (("new code", None, FILES), ("pull request head", head_code, FILES), ("breaks one", breaks_one, FILES[1:]), ("breaks two", breaks_two, FILES[1:])):
    tree = REPO
    if change:
        tree = WS / "tmp" / label.replace(" ", "-")
        tree.mkdir(parents=True)
        shutil.copytree(REPO / "policyengine_us", tree / "policyengine_us")
        shutil.copy(REPO / "pyproject.toml", tree)
        change(tree)
    done = subprocess.run([sys.executable, "-I", "-B", "-c", RUN, CORE, str(tree), *files], capture_output=True, text=True)
    text = done.stdout + done.stderr
    print(f"\n=== {label}: rc {done.returncode}")
    print("\n".join(line[:260] for line in text.splitlines() if re.match(r"(FAILED|ERROR|E  |=+ .*(passed|failed))|\d+ (passed|failed)", line.strip()))[-9000:])
    if not re.search(r"\d+ (passed|failed)", text):
        print(text[-3000:])
    if label == "new code":
        worst = done.returncode
        if worst:
            print(text[-6000:])
sys.exit(worst)
