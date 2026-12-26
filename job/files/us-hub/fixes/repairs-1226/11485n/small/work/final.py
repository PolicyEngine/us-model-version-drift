"""final.py, on a GitHub runner: the last test run in one job. The change on both core versions, the change on top of the released version, and the new and changed cases on main."""
import os, pathlib, shutil, subprocess, sys, time
sys.dont_write_bytecode = True
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(os.environ["PROBEDIR"]); T = pathlib.Path("/w/trees"); T.mkdir(exist_ok=True)
word = lambda n: (F / n).read_text().split()[0]
def sh(*a): subprocess.run([str(x) for x in a], check=True)
def tree(name, sha, patch=None, want=None):
    d = T / name; sh("git", "init", "-q", d)
    for _ in range(3):
        if not subprocess.run(["git", "-C", d, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
        time.sleep(15)
    sh("git", "-C", d, "checkout", "-q", "FETCH_HEAD")
    if patch:
        sh("git", "-C", d, "apply", "--index", F / patch); have = subprocess.run(["git", "-C", str(d), "write-tree"], check=True, capture_output=True, text=True).stdout.strip()
        print(name, "tree is the commit's tree:", have == word(want), flush=True); assert have == word(want)
    return d
new = str(pathlib.Path(CORE).parent / "core-3.50.1")
sh("uv", "pip", "install", "-q", "--python", sys.executable, "--no-deps", "--target", new, "policyengine-core==3.50.1")
head, fit, main = tree("head", word("base"), "change.patch", "tree.txt"), tree("fit", word("released.txt"), "fit.patch", "fit-tree.txt"), tree("main", word("main.txt"))
folders = ["policyengine_us/tests/policy/baseline/gov/states/fl", "policyengine_us/tests/policy/baseline/gov/hhs/tanf"]
health = [f"policyengine_us/tests/code_health/test_{n}.py" for n in ("source_conflicts", "parameter_yaml_keys", "reference_urls", "no_concatenated_reference_urls", "no_in_place_writes_to_cached_arrays", "known_dead_reference_urls", "uprating_placement", "no_builtin_sum_over_entity_calls", "monthly_boolean_add", "no_group_variables_in_person_adds", "core_public_equivalents")]
cases = main / "policyengine_us/tests/policy/new_cases"; cases.mkdir(); [shutil.copy(p, cases) for p in sorted((F / "cases").glob("*.yaml"))]
def yaml(name, d, core, paths):
    code = f"""import os, sys
sys.path[:0] = [{core!r}, {str(d)!r}]; os.chdir({str(d)!r})
import policyengine_core, importlib.metadata as m
print('core', policyengine_core.__file__, flush=True)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({str(d)!r}, p) for p in {paths!r}], {{'verbose': False}}))"""
    return name, [sys.executable, "-I", "-B", "-c", code]
def python(name, d, core, files):
    files = [f for f in files if (d / f).exists()]
    code = f"import os, sys\nsys.path[:0] = [{core!r}, {str(d)!r}]\nos.chdir({str(d)!r})\nimport pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={d}', *{files!r}]))"
    return name, [sys.executable, "-I", "-B", "-c", code]
allhealth = sorted(str(p.relative_to(fit)) for p in (fit / "policyengine_us/tests/code_health").glob("test_*.py"))
jobs = [yaml("change, core 3.49.41", head, CORE, folders), yaml("change, core 3.50.1", head, new, folders), yaml("change on 2.276.19, core 3.49.41", fit, CORE, folders), yaml("new and changed cases on main", main, CORE, ["policyengine_us/tests/policy/new_cases"]),
        python("code checks, core 3.49.41", head, CORE, health), python("code checks, core 3.50.1", head, new, health), python("code checks on 2.276.19", fit, CORE, allhealth), python("code checks on 2.276.19 without the change", fit, CORE, [])]
jobs = jobs[:-1]; run, rc = {}, {}
while jobs or run:
    while jobs and len(run) < 3:
        name, command = jobs.pop(0); log = open(F / f"out{len(rc) + len(run)}.log", "w"); tmp = pathlib.Path(f"/w/tmp/j{len(rc) + len(run)}"); tmp.mkdir(parents=True, exist_ok=True)
        run[name] = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, env=dict(os.environ, TMPDIR=str(tmp))), log
    time.sleep(2)
    for name, (p, log) in list(run.items()):
        if p.poll() is not None: rc[name] = p.returncode, log.name; del run[name]
for name, (code, log) in rc.items():
    text = pathlib.Path(log).read_text(errors="replace").splitlines(); print(f"\n##### {name}: rc {code}")
    keep = [x for x in text if x.startswith("core ") or "Test '" in x or "differs from" in x or " passed" in x or " failed" in x or x.startswith(("FAILED", "ERROR", "E  "))]
    print("\n".join(x[:400] for x in keep[:120] or text[-30:]))
bad = [n for n, (c, _) in rc.items() if c and n != "new and changed cases on main"]
print("SUMMARY:", "all passed" if not bad else "FAILED: " + ", ".join(bad)); sys.exit(1 if bad else 0)
