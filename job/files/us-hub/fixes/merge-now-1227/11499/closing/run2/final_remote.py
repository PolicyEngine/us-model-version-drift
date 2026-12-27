"""On a GitHub runner: apply a local commit's patch to its base, prove the tree, run named tests, the core's formula check against the base, and made-up homes on main, before the repairs and now."""
import os, pathlib, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
HEAD = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n"
run = lambda code: subprocess.run([sys.executable, "-I", "-B", "-c", HEAD + code]).returncode
def show(name, label):
    text = (F / name).read_text()
    return run(f"sys.argv = ['homes', {label!r}]\n" + text)
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
print("base", git("rev-parse", "HEAD"), "asked for", word("base"), flush=True)
homes = show("homes.py", "MAIN")
homes |= show("marker.py", "MAIN")
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
git("-c", "user.name=check", "-c", "user.email=check@example.com", "commit", "-q", "-m", "change")
print("ran at head", word("head"), "against", git("rev-parse", "HEAD^1"), flush=True)
formulas = run("sys.argv = ['policyengine-core', 'check-formulas', '--base-ref', 'HEAD^1']\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())")
print("check-formulas", "FAILED" if formulas else "passed", "rc", formulas, flush=True)
homes |= show("homes.py", "NOW")
files = [f for f in (F / "tests.txt").read_text().split() if (pathlib.Path(TREE) / f).exists()]
missing = [f for f in (F / "tests.txt").read_text().split() if f not in files]
print("not in the tree:", missing or "none", flush=True)
shutil.copy(F / "probe.yaml", f"{TREE}/policyengine_us/tests/policy/probe.yaml")
yaml = [f for f in files if not f.endswith(".py") and not f.endswith("code_health")] + ["policyengine_us/tests/policy/probe.yaml"]
bad_yaml = run(f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, p) for p in {yaml!r}], {{'verbose': False}}))""")
print("YAML rc", bad_yaml, flush=True)
os.unlink(f"{TREE}/policyengine_us/tests/policy/probe.yaml")
CHECKS = "policyengine_us/tests/code_health"
py = [f for f in files if f.endswith(".py")] + [f"{CHECKS}/test_{n}.py" for n in ("source_conflicts", "parameter_yaml_keys", "reference_urls", "no_concatenated_reference_urls", "no_in_place_writes_to_cached_arrays", "known_dead_reference_urls", "uprating_placement")]
print("##### Python tests", py, flush=True)
bad_py = run(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir={TREE}', *{py!r}]))")
print("Python rc", bad_py, flush=True)
whole = run(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir={TREE}', '{CHECKS}']))")
print("the whole folder of code checks, rc", whole, "(some of them need the project's own test setup)", flush=True)
git("apply", "--index", str(F / "undo.patch"))
homes |= show("homes.py", "BEFORE")
word_for = lambda bad: "FAILED" if bad else "passed"
print("SUMMARY: YAML", word_for(bad_yaml), "| Python", word_for(bad_py), "| check-formulas", word_for(formulas), "| homes", "FAILED" if homes else "ran")
sys.exit(1 if bad_yaml or bad_py or formulas or homes else 0)
