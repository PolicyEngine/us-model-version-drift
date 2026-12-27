"""mut.py, on a GitHub runner: the new test cases on the code of the commit before, and on the new code with one edit taken back at a time."""
import os, pathlib, subprocess, sys, time
T0 = time.time(); CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(os.environ["PROBEDIR"]); T = pathlib.Path("/w/mut"); T.mkdir(exist_ok=True); d = T / "now"
word = lambda n: (F / n).read_text().split()[0]
subprocess.run(["git", "init", "-q", d], check=True)
for _ in range(3):
    if not subprocess.run(["git", "-C", d, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    time.sleep(15)
g = lambda *a: subprocess.run(["git", "-C", str(d), "-c", "user.name=t", "-c", "user.email=t@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
g("checkout", "-q", "FETCH_HEAD"); g("apply", "--index", str(F / "prev.patch")); print("commit before:", g("write-tree") == word("prevtree.txt")); g("commit", "-q", "-m", "prev"); prev = g("rev-parse", "HEAD")
g("checkout", "-q", "FETCH_HEAD"); g("apply", "--index", str(F / "change.patch")); print("new commit:", g("write-tree") == word("tree.txt")); g("commit", "-q", "-m", "now"); now = g("rev-parse", "HEAD")
V = d / "policyengine_us/variables/gov/states/fl/dcf/tanf"; TESTS = "policyengine_us/tests/policy/baseline/gov/states/fl/dcf/tanf"
def tests(name):
    code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {str(d)!r}]; os.chdir({str(d)!r})
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{str(d / TESTS)!r}], {{'verbose': False}}))"""
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True); L = (r.stdout + r.stderr).splitlines()
    print(f"[{time.time() - T0:.0f} s] ## {name}"); 
    for x in L:
        if x.startswith("FAILED") or "is not close" in x or (" passed" in x or " failed" in x) and "==" in x or "Test '" in x or "SyntaxError" in x: print("     ", x[:260])
    sys.stdout.flush()
tests("the new commit"); g("checkout", "-q", prev, "--", "policyengine_us/variables"); tests("new cases on the code of the commit before"); g("checkout", "-q", now, "--", "policyengine_us/variables")
ENTRY = '    if has_input_for_period(person.simulation, "fl_tca_is_in_filing_unit", period):\n        return np.zeros(person.count, dtype=bool)\n'
PREG = "    unclear |= (\n        ~minor_child\n        & stays\n        & ~named\n        & spm_unit.any(pregnant_parent_leaves)\n        & ~spm_unit.any(before_birthday)\n    )\n"
M = [("1 the entry doesn't settle the birthday month", "_family.py", ENTRY, ""),
     ("2 upper limit back", "_family.py", "        & (ssi_child_income >= standard - left)\n", "        & (ssi_child_income >= standard - left)\n        & (ssi_child_income < left)\n"),
     ("2b lower limit, > for >=", "_family.py", "(ssi_child_income >= standard - left)", "(ssi_child_income > standard - left)"),
     ("2c only support of the child on SSI", "_family.py", "where(child, income * receives_ssi, support * only_ssi_children)", "where(child, support * receives_ssi, support * only_ssi_children)"),
     ("2d an adult on SSI doesn't count", "_family.py", "    adult = (\n        ~minor_child\n        & (spm_unit.sum(~minor_child) == 1)", "    adult = (\n        ~minor_child\n        & ~receives_ssi\n        & (spm_unit.sum(~minor_child) == 1)"),
     ("3 pregnant parent on SSI", "_family.py", PREG, ""),
     ("3b also with a second child", "_family.py", "        & spm_unit.any(pregnant_parent_leaves)\n        & ~spm_unit.any(before_birthday)\n", "        & spm_unit.any(pregnant_parent_leaves)\n"),
     ("3c also a named adult", "_family.py", "        & stays\n        & ~named\n        & spm_unit.any(pregnant_parent_leaves)", "        & stays\n        & spm_unit.any(pregnant_parent_leaves)"),
     ("4 split homes", "_family.py", "    if not rows.size:\n        return split\n", "    return split\n"),
     ("4b everybody on SSI too", "_family.py", "        & household.any(~gets_ssi(person, period))\n    )\n    if not rows.size", "    )\n    if not rows.size"),
     ("4c relatives whom the ids show count as parents", "_family.py", "parent_open & old_enough & ~is_other_relative(first, second, member, rows)", "parent_open & old_enough"),
     ("4d a parent of any age", "_family.py", "is_young |= possible & old_enough & (age[member] < limit)", "is_young |= possible & old_enough"),
     ("4e the entry doesn't settle a split home", "_family.py", '    split = np.zeros(person.count, dtype=bool)\n    if has_input_for_period(person.simulation, "fl_tca_is_in_filing_unit", period):\n        return split\n', "    split = np.zeros(person.count, dtype=bool)\n"),
     ("4f minor child", "eligibility/fl_tca_minor_child.py", "return where(split, under_limit, (under_limit | birthday_month) & ~married)", "return (under_limit | birthday_month) & ~married"),
     ("4g payee, defaults", "fl_tca_is_payee.py", "((only_adult | pregnant_applicant | married_parent) & ~split)", "(only_adult | pregnant_applicant | married_parent)"),
     ("4h payee, own household", "fl_tca_is_payee.py", "~can_live_with_own_parent(person, period) & ~split", "~can_live_with_own_parent(person, period)"),
     ("4i eligible", "eligibility/fl_tca_eligible.py", "(shares_home & spm_unit.any(minor_child))", "(shares_unit & spm_unit.any(minor_child))"),
     ("4j earned", "income/fl_tca_gross_earned_income.py", "            & ~young_family_is_split(person, period, parameters)\n", ""),
     ("4k unearned", "income/fl_tca_monthly_unearned_income.py", "        in_parts &= ~young_family_is_split(person, period, parameters)\n", ""),
     ("4l group", "fl_tca_is_in_filing_unit.py", "return in_unit | young_family_is_split(person, period, parameters)", "return in_unit")]
for name, f, old, new in M:
    p = V / f; s = p.read_text(); n = s.count(old)
    if name.startswith("1 "): i = s.index("def birthday_month_is_in_doubt"); assert s[i:].count(old) == 1; p.write_text(s[:i] + s[i:].replace(old, new))
    else: assert n == 1, (name, n); p.write_text(s.replace(old, new))
    tests(name); p.write_text(s)
print("clean:", g("status", "--porcelain") == ""); print(f"SUMMARY: done after {time.time() - T0:.0f} s")
