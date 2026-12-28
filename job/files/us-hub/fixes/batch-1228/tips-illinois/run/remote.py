"""On a GitHub runner: fetch a base commit that is on GitHub, apply a local commit's patch, prove that the tree is that commit's, compare made-up homes before and after, and run named tests."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
print("ran at", word("head"), "against", word("base"), flush=True)
git("-c", "user.name=check", "-c", "user.email=check@example.org", "commit", "-q", "-m", "change")
bad = 0


def run(code, tree=TREE):
    return subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\n" + code]).returncode


r = run(f"from policyengine_core.scripts.policyengine_command import main\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {word('base')!r}]\nsys.exit(main())")
print("FORMULA CHECK", "FAILED" if r else "passed", flush=True); bad |= 4 if r else 0
if (F / "homes.py").exists():
    git("worktree", "add", "-q", "--detach", "/w/base-tree", word("base")); worked = True
    for side, tree in (("OLD", "/w/base-tree"), ("NEW", TREE)):
        r = run(f"import runpy\nsys.argv = ['homes.py', {side!r}, '/w/{side}.json']\nrunpy.run_path({str(F / 'homes.py')!r}, run_name='__main__')", tree)
        print("HOMES", side, "FAILED" if r else "worked out", flush=True); worked = worked and not r
    if worked: worked = not subprocess.run([sys.executable, "-I", str(F / "compare.py"), "/w/OLD.json", "/w/NEW.json"]).returncode
    bad |= 0 if worked else 8
sys.stdout.flush()
CASES = "policyengine_us/tests/policy/baseline/gov/states/"
import shutil
NEWCASES = f"/w/base-tree/{CASES}il/isbe/eligibility/il_isbe_teen_parent_absent_parent_id.yaml"
shutil.copy(f"{TREE}/{CASES}il/isbe/eligibility/il_isbe_teen_parent_absent_parent_id.yaml", NEWCASES)
for what, side, tree, case in (("new Illinois cases on main", "/w/base-tree", "/w/base-tree", NEWCASES),
                               ("Georgia low income credit on main", "/w/base-tree", "/w/base-tree", f"/w/base-tree/{CASES}ga/tax/income/credits/ga_low_income_credit.yaml"),
                               ("Georgia low income credit now", TREE, TREE, f"{TREE}/{CASES}ga/tax/income/credits/ga_low_income_credit.yaml")):
    r = run(f"""import contextlib, io, re, policyengine_us
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
text = io.StringIO()
with contextlib.redirect_stdout(text): r = run_tests(CountryTaxBenefitSystem(), [{case!r}], {{'verbose': False}})
print('ALONE', {what!r}, [l for l in text.getvalue().splitlines() if re.search(r'[0-9]+ (passed|failed|error)', l)] or text.getvalue()[-1500:])
sys.exit(r)""", tree)
sys.stdout.flush()
files = (F / "tests.txt").read_text().split()
gone = [f for f in files if not (pathlib.Path(TREE) / f).exists()]
if gone: print("NOT THERE:", gone, flush=True); bad |= 16
yaml, py = [f for f in files if not f.endswith(".py") and "code_health" not in f], [f for f in files if f.endswith(".py") or "code_health" in f]
if yaml:
    r = run(f"""import policyengine_us, policyengine_core
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, p) for p in {yaml!r}], {{'verbose': False}}))""")
    print("YAML", "FAILED" if r else "passed", flush=True); bad |= 1 if r else 0
if py:
    r = run(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={TREE}', *{py!r}]))")
    print("PYTHON", "FAILED" if r else "passed", flush=True); bad |= 2 if r else 0
old = CORE.rsplit("core-", 1)[0] + "core-3.49.38"  # an older core version that pyproject.toml allows
if os.path.isdir(old):
    new, CORE = CORE, old
    il = f"{TREE}/policyengine_us/tests/policy/baseline/gov/states/il/isbe"; tip = f"{TREE}/policyengine_us/tests/policy/baseline/gov/irs/income/taxable_income/deductions/tip_income"
    r = run(f"""import policyengine_us, policyengine_core
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{il!r}, {tip!r}], {{'verbose': False}}))""")
    three = [f"policyengine_us/tests/{t}.py" for t in ("core/test_ssi_deeming_calculation_counts", "test_income_concept_parity", "test_state_benefit_railroad_income")]
    q = run(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '-W', 'ignore', '--tb=line', '--rootdir={TREE}', *{three!r}]))")
    print("SUMMARY core 3.49.38: YAML", "FAILED" if r else "passed", "| Python", "FAILED" if q else "passed", flush=True); bad |= 32 if r or q else 0
else:
    print("no core 3.49.38 here", flush=True)
print("SUMMARY: YAML", "FAILED" if bad & 1 else "passed", "| Python", "FAILED" if bad & 2 else "passed", "| formula check", "FAILED" if bad & 4 else "passed", "| homes", "FAILED" if bad & 8 else "worked out")
sys.exit(1 if bad else 0)
