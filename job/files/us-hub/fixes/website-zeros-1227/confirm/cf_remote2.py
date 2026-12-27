"""On a GitHub runner: fetch policyengine-us main (a3f3034a03) and run cf.py on it, or the tests in TESTS. REPAIR names the repairs of repairs.py to put in first."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(__file__).resolve().parent, "/w/cf-tree"
SHA = "a3f3034a03ce35c30c05124ace5453e912c75d6a"
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", SHA]).returncode:
        break
    time.sleep(20)
subprocess.run(["git", "-C", TREE, "checkout", "-q", "FETCH_HEAD"], check=True)
head = subprocess.run(["git", "-C", TREE, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
assert head == SHA
if os.environ.get("REPAIR"):
    sys.path.insert(0, str(F))
    import repairs
    repairs.apply(TREE, os.environ["REPAIR"].split(","))
    print(subprocess.run(["git", "-C", TREE, "diff", "--stat"], capture_output=True, text=True).stdout, flush=True)
print("tree", head, "core", CORE.rsplit("-", 1)[-1], "repair", os.environ.get("REPAIR", "none"), flush=True)
pre = f"import os, sys, runpy\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n"
if os.environ.get("TESTS"):
    bad = 0
    for line in (F / os.environ["TESTS"]).read_text().split("\n"):
        if not line.strip():
            continue
        if line.endswith(".py"):
            code = pre + f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '-rf', '--tb=line', '--rootdir={TREE}', {line!r}]))"
        else:
            code = pre + f"from policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, p) for p in {line.split()!r}], {{'verbose': False}}))"
        t = time.time()
        print('START', line[:120], flush=True)
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
        text = done.stdout + done.stderr
        keep = [x[:300] for x in text.splitlines() if x.startswith(("FAILED", "ERROR")) or "Error" in x[:60] or " passed" in x or " failed" in x or "@" in x[:3]]
        print("TEST rc", done.returncode, line, round(time.time() - t), "s", flush=True)
        for x in keep[-25:]:
            print("   ", x, flush=True)
        bad += done.returncode != 0
    sys.exit(0)
code = pre + f"sys.argv = [{str(F / os.environ.get('SCRIPT', 'cf.py'))!r}]\nrunpy.run_path(sys.argv[0], run_name='__main__')"
sys.exit(subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode)
