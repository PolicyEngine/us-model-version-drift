"""On a GitHub runner: the final commit's tree on its own main; the formula check and the rules guard with core 3.54.0; the listed tests with core 3.49.41, 3.50.1 and 3.54.0."""
import os, pathlib, re, shutil, subprocess, sys, time
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"; word = lambda n: (F / n).read_text().split()[0]
CORES = {"3.49.41": next(p for p in sys.path if "/runtime/core-" in p), "3.50.1": "/w/tmp/core-3.50.1", "3.54.0": "/w/tmp/core-3.54.0"}; assert "3.49.41" in CORES["3.49.41"], CORES
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("main")]).returncode: break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD"); print("main", git("rev-parse", "HEAD")); git("apply", "--index", str(F / "final/whole.patch")); have = git("write-tree"); print("tree", have, "is the commit's tree:", have == word("final/tree.txt"), "commit", word("head"), flush=True); assert have == word("final/tree.txt")
git("-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "change")
for v in ("3.50.1", "3.54.0"): subprocess.run([shutil.which("uv"), "pip", "install", "-q", "--python", sys.executable, "--no-deps", "--target", CORES[v], f"policyengine-core=={v}"], check=True)
def run(core, code): return subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{core!r}, {TREE!r}]\nos.chdir({TREE!r})\n" + code], capture_output=True, text=True)
files = (F / "tests.txt").read_text().split(); assert all((pathlib.Path(TREE) / f).exists() for f in files); py = [f for f in files if f.endswith(".py")]; folders = [f for f in files if f not in py]
bad = 0; last = lambda r: re.findall(r"\d+ (?:passed|failed)[^\n]*", re.sub(r"\x1b\[[0-9;]*m", "", r.stdout + r.stderr))[-1:]
for cmd in (["check-formulas"], ["rules", "guard"]):
    r = run(CORES["3.54.0"], f"sys.argv = ['policyengine-core', *{cmd!r}, '--base-ref', {word('main')!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"); bad |= r.returncode; print("\n##### " + " ".join(cmd), "rc", r.returncode, "\n" + (r.stdout + r.stderr)[-1800:], flush=True)
for v, core in CORES.items():
    a = run(core, "import policyengine_core, importlib.metadata as m\nprint([d.version for d in m.distributions(path=[sys.path[0]]) if d.metadata['Name'].lower().replace('_', '-') == 'policyengine-core'], policyengine_core.__file__)"); print("\n##### core", v, a.stdout.strip(), flush=True)
    r = run(core, f"from policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, p) for p in {folders!r}], {{'verbose': False}}))"); bad |= r.returncode; print("YAML rc", r.returncode, last(r), flush=True)
    if r.returncode: print((r.stdout + r.stderr)[-3000:], flush=True)
    r = run(core, f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir={TREE}', *{py!r}]))"); bad |= r.returncode; print("Python rc", r.returncode, last(r), flush=True)
    if r.returncode: print((r.stdout + r.stderr)[-3000:], flush=True)
sys.exit(1 if bad else 0)
