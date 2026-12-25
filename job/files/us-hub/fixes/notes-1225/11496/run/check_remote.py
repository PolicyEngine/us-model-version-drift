"""On a GitHub runner: fetch the base commit of policyengine-us, apply one patch, prove that the tree is the commit's, and run its tests."""
import os, pathlib, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent
CORE = next(p for p in sys.path if "/runtime/core-" in p)
TREE = "/w/change-tree"
FOLDER = "policyengine_us/tests/policy/baseline/gov/states/or/delc/erdc"
FOUR = [f"{FOLDER}/{n}.yaml" for n in ("integration", "or_erdc_allowable_child_care_cost", "or_erdc_maximum_monthly_rate", "or_erdc_payable_hours")]
HEALTH = [f"policyengine_us/tests/code_health/test_{n}.py" for n in (
    "source_conflicts", "parameter_yaml_keys", "reference_urls", "no_concatenated_reference_urls",
    "no_in_place_writes_to_cached_arrays", "known_dead_reference_urls", "uprating_placement")]


def git(*a, **k):
    return subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True, **k).stdout.strip()


def python(code):
    return subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n" + code]).returncode


def yaml_tests(label, files):
    print(f"\n##### {label}", flush=True)
    code = python(f"""import policyengine_us, policyengine_core
print('pe-us', policyengine_us.__file__, 'core', policyengine_core.__file__)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, p) for p in {files!r}], {{'verbose': False}}))""")
    print(f"##### {label}: rc {code}", flush=True)
    return code


def health(label, files):
    print(f"\n##### {label}", flush=True)
    code = python(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir={TREE}', *{files!r}]))")
    print(f"##### {label}: rc {code}", flush=True)
    return code


subprocess.run(["git", "init", "-q", TREE], check=True)
base = (HERE / "base.txt").read_text().strip()
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
print("base commit", git("rev-parse", "HEAD"), "core", CORE, flush=True)
done = {}
done["register check at the base (expected to fail)"] = health("register check at the base", HEALTH[:1])
patch = str(HERE / "change.patch")
git("apply", "--index", f"--include={FOUR[3]}", patch)
done["new cases on the base formula (expected to fail)"] = yaml_tests("new cases on the base formula", FOUR[3:])
git("reset", "-q", "--hard")
git("apply", "--index", patch)
want = (HERE / "tree.txt").read_text().strip()
have = git("write-tree")
print("tree", have, "is the commit's tree:", have == want, flush=True)
if have != want:
    sys.exit("another tree")
must = {"four test files": yaml_tests("four test files", FOUR), "program folder": yaml_tests("program folder", [FOLDER]),
        "code health": health("code health", HEALTH)}
print(f"\n##### what moves with the new inputs", flush=True)
must["probe"] = python((HERE / "moves.py").read_text())
print("\nSUMMARY", {**done, **must})
sys.exit(any(must.values()))
