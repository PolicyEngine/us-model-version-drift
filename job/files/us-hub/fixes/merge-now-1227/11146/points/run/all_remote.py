"""On a GitHub runner: the households on main, before the newest commits and at the head; the comparison; then the change's own test files."""
import os, pathlib, subprocess, sys, tempfile, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
word = lambda n: (F / n).read_text().split()[0]


def tree(name):
    path = f"/w/tree-{name}"
    git = lambda *a: subprocess.run(["git", "-C", path, *a], capture_output=True, text=True)
    subprocess.run(["git", "init", "-q", path], check=True)
    for tried in range(3):
        if not git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word(name)).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    have = git("rev-parse", "HEAD").stdout.strip()
    print("#####", name, have, "is the commit:", have == word(name), "core", CORE.rsplit("-", 1)[1], flush=True)
    if have != word(name):
        sys.exit("another commit")
    return path


def run(path, code):
    start = f"import os, sys\nsys.path[:0] = [{CORE!r}, {path!r}, {str(F)!r}]\nos.chdir({path!r})\n"
    return subprocess.run([sys.executable, "-I", "-B", "-c", start + code], env={**os.environ, "TMPDIR": tempfile.mkdtemp()}).returncode


script = lambda path, name, *args: run(path, f"import runpy\nsys.argv = {[name, *args]!r}\nrunpy.run_path({str(F / name)!r}, run_name='__main__')")
bad, files = [], []
paths = {name: tree(name) for name in ("base", "prior", "head")}
for name, path in paths.items():
    files.append(f"/tmp/points-{name}.json")
    if script(path, "calc.py", files[-1], name):
        sys.exit(f"the households failed on {name}")
if script(paths["head"], "compare.py", *files):
    bad.append("named homes")
tests = [t for t in (F / "tests.txt").read_text().split()]
code = run(paths["head"], f"""import policyengine_us, policyengine_core
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({paths['head']!r}, p) for p in {[t for t in tests if t.endswith('.yaml')]!r}], {{'verbose': False}}))""")
print("##### YAML rc", code, flush=True)
if code:
    bad.append("YAML")
code = run(paths["head"], f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={paths['head']}', *{[t for t in tests if t.endswith('.py')]!r}]))")
print("##### Python rc", code, flush=True)
if code:
    bad.append("Python")
print("SUMMARY:", "FAILED " + " ".join(bad) if bad else "all passed")
sys.exit(1 if bad else 0)
