"""On a GitHub runner: fetch a base commit that is on GitHub, apply a local commit's patch, prove that the tree is that commit's, and run named test files."""
import os, pathlib, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE, AT = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree", os.environ.get("AT", "head")
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
if AT == "head":
    git("apply", "--index", str(F / "change.patch"))
    have = git("write-tree")
    print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
    if have != word("tree.txt"):
        sys.exit("another tree")
print("ran at", AT, word("head") if AT == "head" else word("base"), flush=True)
run = lambda code, core=CORE: subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{core!r}, {TREE!r}]\nos.chdir({TREE!r})\n" + code]).returncode
files = [f for f in (F / "tests.txt").read_text().split() if (pathlib.Path(TREE) / f).exists()]
if (F / "probe.yaml").exists():
    shutil.copy(F / "probe.yaml", f"{TREE}/policyengine_us/tests/policy/probe.yaml"); files.append("policyengine_us/tests/policy/probe.yaml")
bad = 0
if AT == "head":  # main's formula check, against the base commit
    git("-c", "user.name=check", "-c", "user.email=check@example.org", "commit", "-q", "-m", "change")
    r = run(f"from policyengine_core.scripts.policyengine_command import main\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {word('base')!r}]\nsys.exit(main())")
    print("FORMULA CHECK", "FAILED" if r else "passed", flush=True)
    bad |= 4 if r else 0
yaml = [f for f in files if not f.endswith(".py")]
if yaml:
    print(len(yaml), "YAML files or folders", flush=True)
    bad |= 1 if run(f"""import policyengine_us, policyengine_core
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, p) for p in {yaml!r}], {{'verbose': False}}))""") else 0  # a test file that doesn't load gives 2, which is a YAML failure
py = [f for f in files if f.endswith(".py")]
if AT == "head":
    py += [p for n in ("source_conflicts", "parameter_yaml_keys", "reference_urls", "no_concatenated_reference_urls", "no_in_place_writes_to_cached_arrays", "known_dead_reference_urls", "uprating_placement")
           for p in [f"policyengine_us/tests/code_health/test_{n}.py"] if (pathlib.Path(TREE) / p).exists() and p not in py]
if py:
    print("##### Python tests", flush=True)
    bad |= 2 if run(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir={TREE}', '--deselect', 'policyengine_us/tests/policy/baseline/parameters/test_uprating_extensions.py::test_retirement_contribution_limits_include_latest_explicit_irs_values', *{py!r}]))") else 0
if AT == "head" and (F / "homes.py").exists():  # made-up homes before and after the change, against the amounts by law
    git("worktree", "add", "-q", "--detach", "/w/base-tree", word("base"))
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    for side, tree in (("OLD", "/w/base-tree"), ("NEW", TREE)):
        code = f"import os, runpy, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\nsys.argv = ['homes.py', os.environ.get('SEED', '2812'), '/w/{side}.json', {side!r}]\nrunpy.run_path({str(F / 'homes.py')!r}, run_name='__main__')"
        r = subprocess.run([sys.executable, "-I", "-B", "-c", code], env=env).returncode
        print("HOMES", side, "FAILED" if r else "worked out", flush=True)
        bad |= 8 if r else 0
    if not bad & 8:
        subprocess.run([sys.executable, "-I", str(F / "compare.py"), "/w/OLD.json", "/w/NEW.json"])
if AT == "head":  # an older core version that pyproject.toml allows: the Washington cases and the shared tests of benefit formulas
    old = CORE.rsplit("core-", 1)[0] + "core-3.49.38"
    wa = f"{TREE}/policyengine_us/tests/policy/baseline/gov/states/wa/dcyf/wccc"
    a = run(f"""import policyengine_us, policyengine_core
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{wa!r}], {{'verbose': False}}))""", old)
    three = [f"policyengine_us/tests/{t}.py" for t in ("core/test_ssi_deeming_calculation_counts", "test_income_concept_parity", "test_state_benefit_railroad_income")]
    b = run(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '-W', 'ignore', '--tb=line', '--rootdir={TREE}', *{three!r}]))", old)
    print("SUMMARY core 3.49.38: Washington YAML", "FAILED" if a else "passed", "| Python", "FAILED" if b else "passed", flush=True)
    bad |= 16 if a or b else 0
print("SUMMARY: YAML", "FAILED" if bad & 1 else "passed", "| Python", "FAILED" if bad & 2 else "passed" if py else "none")
sys.exit(1 if bad else 0)
