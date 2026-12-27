"""On a GitHub runner: the final commit's tree; the listed tests with core 3.49.41 and then with core 3.50.1; at the end one trial."""
import os, pathlib, re, shutil, subprocess, sys, time
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"; word = lambda n: (F / n).read_text().split()[0]; CORES = {"3.49.41": next(p for p in sys.path if "/runtime/core-" in p), "3.50.1": "/w/tmp/core-3.50.1"}; assert "3.49.41" in CORES["3.49.41"], CORES
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD"); git("apply", "--index", str(F / "change.patch")); have = git("write-tree"); print("tree", have, "is the commit's tree:", have == word("tree.txt"), "commit", word("head"), flush=True); assert have == word("tree.txt")
subprocess.run([shutil.which("uv"), "pip", "install", "-q", "--python", sys.executable, "--no-deps", "--target", CORES["3.50.1"], "policyengine-core==3.50.1"], check=True)
def run(core, code, **kw): return subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{core!r}, {TREE!r}]\nos.chdir({TREE!r})\n" + code], **kw)
files = (F / "tests.txt").read_text().split(); assert all((pathlib.Path(TREE) / f).exists() for f in files); py = [f for f in files if f.endswith(".py")]; folders = [f for f in files if f not in py]
def yaml_code(fs): return f"from policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, p) for p in {fs!r}], {{'verbose': False}}))"
bad = 0; last = lambda r: re.findall(r"\d+ (?:passed|failed)[^\n]*", re.sub(r"\x1b\[[0-9;]*m", "", r.stdout + r.stderr))[-1:]
for v, core in CORES.items():
    a = run(core, "import policyengine_core, importlib.metadata as m\nprint([d.version for d in m.distributions(path=[sys.path[0]]) if d.metadata['Name'].lower().replace('_', '-') == 'policyengine-core'], policyengine_core.__file__)", capture_output=True, text=True); print("\n##### core", v, a.stdout.strip(), flush=True)
    r = run(core, yaml_code(folders), capture_output=True, text=True); bad |= r.returncode; print("YAML rc", r.returncode, last(r), flush=True)
    if r.returncode: print((r.stdout + r.stderr)[-3000:], flush=True)
    r = run(core, f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir={TREE}', *{py!r}]))", capture_output=True, text=True); bad |= r.returncode; print("Python rc", r.returncode, last(r), flush=True)
    if r.returncode: print((r.stdout + r.stderr)[-3000:], flush=True)
p = pathlib.Path(TREE) / "policyengine_us/variables/gov/states/in/ihcda/eap/in_eap_possible_exchange_student.py"; was = p.read_text(); a = "person.spm_unit.all(noncitizen & (secondary | college))"; assert was.count(a) == 1; p.write_text(was.replace(a, a.replace(".all(", ".any(")))
r = run(CORES["3.49.41"], yaml_code(folders[:1]), capture_output=True, text=True); out = re.sub(r"\x1b\[[0-9;]*m", "", r.stdout + r.stderr); print("\ntrial: one such student in a unit is enough: rc", r.returncode, sorted(set(re.findall(r"Case \d+", "\n".join(re.findall(r"Test '[^\n]*'|FAILED [^\n]*", out))))), last(r), flush=True)
sys.exit(1 if bad else 0)
