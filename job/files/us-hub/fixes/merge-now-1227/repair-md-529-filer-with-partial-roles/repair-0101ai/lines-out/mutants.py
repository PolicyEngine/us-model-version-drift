"""On a GitHub runner: the change's own cases with each new line of the formula taken out, one at a time, and the formula check."""
import os, pathlib, re, subprocess, sys

F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
CORE = next(p for p in sys.path if "/runtime/core-" in p)
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base"))
git("checkout", "-q", "FETCH_HEAD")
git("apply", "--index", str(F / "change.patch"))
print("tree is the commit's tree:", git("write-tree") == word("tree.txt"), flush=True)
git("-c", "user.name=test", "-c", "user.email=test", "commit", "-q", "-m", "change")
D = pathlib.Path(TREE) / "policyengine_us/variables/gov/states/md/tax/income/agi/subtractions/plan_529_contributions/md_529_deduction.py"
Y = "policyengine_us/tests/policy/baseline/gov/states/md/tax/income/agi/subtractions/plan_529_contributions"
P = "policyengine_us/tests/core/test_md_529_partial_roles.py"
env = {**os.environ, "PYTHONPATH": os.pathsep.join([CORE, TREE])}
HEAD = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n"
yaml_code = HEAD + f"from policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [{TREE + '/' + Y!r}], {{'verbose': False}}))"
py_code = HEAD + f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir={TREE}', {P!r}]))"
whole = D.read_text()
M = [
    ("nothing taken out", "", ""),
    ("complete lists aren't checked", "where(all_roles, valid, named)", "where(all_roles, True, named)"),
    ("one head by role not asked", "valid = one_head & (", "valid = ("),
    ("at most one spouse by role not asked", "(tax_unit.sum(role == roles.SPOUSE) <= 1)", "True"),
    ("several flagged heads allowed", "(tax_unit.sum(first) == 1) & (", "tax_unit.any(first) & ("),
    ("the head can be the spouse", "tax_unit.sum(second & ~first) == 1", "tax_unit.any(second)"),
    ("partial lists always stop", "where(all_roles, valid, named)", "where(all_roles, valid, False)"),
    ("calculated dependents count", "candidates = where(tax_unit.project(told), adults, candidates)", "pass"),
    ("parent entry not read", "not_filer = members(", "not_filer = False & members("),
    ("unrelated entry not read", "| ~members(\n            \"is_related_to_head_or_spouse\", period\n        )", "| False"),
    ("a child's count with a gift is dropped", "dependent & ~possible_child & (amounts > 0)", "dependent & (amounts > 0)"),
    ("a count without a gift is dropped", "dependent & ~possible_child & (amounts > 0)", "dependent & ~possible_child"),
    ("a dependent's own count holds for the filer", "use_income & candidates & own_count", "use_income & candidates & own_count & False"),
]
for name, old, new in M:
    if old:
        assert whole.count(old) == 1, (name, whole.count(old))
    D.write_text(whole.replace(old, new) if old else whole)
    failed = []
    for kind, code in (("yaml", yaml_code), ("python", py_code)):
        done = subprocess.run([sys.executable, "-B", "-c", code], cwd=TREE, env=env, capture_output=True, text=True); out = done.stdout + done.stderr
        last = next((x for x in reversed(out.split("\n")) if re.search(r"\d+ (passed|failed|error)", x)), out.strip()[-300:])
        failed.append(f"{kind} rc {done.returncode}: {last.strip('= ')}")
        for x in sorted({x[:230] for x in out.split("\n") if x.startswith("FAILED")}):
            failed.append("   " + x)
    print("#####", name, "|", "\n".join(failed), flush=True)
D.write_text(whole); print("put back:", git("status", "--porcelain") == "", flush=True)
code = f"import sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', '{word('base')}']\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
done = subprocess.run([sys.executable, "-B", "-c", code], cwd=TREE, env=env, capture_output=True, text=True)
print("##### FORMULA CHECK"); print((done.stdout + done.stderr)[-3000:]); print("formula check ended with", done.returncode)
print("SUMMARY: done")
