"""On a GitHub runner: today's main, main with the change, and main with the change in two trimmed forms. Tests, the formula check and a timing."""
import os, pathlib, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
word = lambda n: (F / n).read_text().split()[0]
M, B, C, N = "/w/t-main", "/w/t-change", "/w/t-nodrop", "/w/t-nohook"
git = lambda t, *a: subprocess.run(["git", "-C", t, "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", M], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", M, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git(M, "checkout", "-q", "FETCH_HEAD")
shutil.copytree(M, B, symlinks=True)
subprocess.run(["git", "-C", B, "update-index", "-q", "--refresh"])
git(B, "apply", "--index", str(F / "change.patch"))
print("tree is the merged tree:", git(B, "write-tree") == word("tree.txt"), flush=True)
git(B, "commit", "-q", "-m", "x")
FILE = "policyengine_us/variables/gov/states/id/tafi/income/id_tafi_countable_earned_income.py"
def trimmed(target, old, new):
    shutil.copytree(B, target, symlinks=True)
    p = pathlib.Path(target) / FILE
    text = p.read_text()
    assert text.count(old) == 1, (old, text.count(old))
    p.write_text(text.replace(old, new))
trimmed(C, "if prev is None or not np.array_equal(prev, new_exact):", "if False:")
trimmed(N, "\n_install_id_tafi_precision_hooks()\n", "\n")
run = lambda t, code: subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {t!r}]\nos.chdir({t!r})\n" + code]).returncode
def py(t, *files):
    return run(t, f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir={t}', *{list(files)!r}]))")
def yaml(t, *files):
    shutil.copy(F / "probe.yaml", f"{t}/policyengine_us/tests/policy/probe.yaml")
    return run(t, f"""import policyengine_us, policyengine_core
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({t!r}, p) for p in {list(files)!r}], {{'verbose': False}}))""")
REAL = "policyengine_us/tests/core/test_social_security_real_core.py"
REF = "policyengine_us/tests/core/test_id_tafi_income_reforms.py"
TAFI = "policyengine_us/tests/policy/baseline/gov/states/id/tafi"
PROBE = "policyengine_us/tests/policy/probe.yaml"
say = lambda *a: print("#####", *a, flush=True)
say("formula check, change against main"); r = run(B, f"sys.argv=['policyengine-core','check-formulas','--base-ref',{word('base')!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"); say("RC formulas", r)
for name, t in (("main", M), ("change", B), ("change without the second drop", C), ("change without the hooks", N)):
    say("engine test file at", name); say("RC engine", name, py(t, REAL))
say("TAFI cases at main"); say("RC tafi main", yaml(M, PROBE))
say("TAFI cases at the change"); say("RC tafi change", yaml(B, TAFI, PROBE))
say("TAFI cases without the hooks"); say("RC tafi nohook", yaml(N, TAFI, PROBE))
say("reform tests at the change"); say("RC reforms change", py(B, REF, "policyengine_us/tests/test_income_concept_parity.py", "policyengine_us/tests/test_state_benefit_railroad_income.py"))
say("reform tests without the hooks"); say("RC reforms nohook", py(N, REF))
TIME = """
import time
from policyengine_us import Simulation
def home(w):
    people = {'a': {'age': {'2026': 40}, 'employment_income': {'2026': w}, 'taxable_interest_income': {'2026': 500}, 'social_security': {'2026': 0}},
              'b': {'age': {'2026': 38}, 'employment_income': {'2026': 20000}}, 'c': {'age': {'2026': 9}}, 'd': {'age': {'2026': 5}}}
    m = list(people)
    return {'people': people, 'marital_units': {'1': {'members': ['a','b']}, '2': {'members': ['c']}, '3': {'members': ['d']}}, 'tax_units': {'t': {'members': m}}, 'families': {'f': {'members': m}}, 'spm_units': {'s': {'members': m}}, 'households': {'h': {'members': m, 'state_code': {'2026': 'CA'}}}}
Simulation(situation=home(1000)).calculate('household_net_income', 2026)
for turn in range(3):
    s = time.time(); x = []
    for w in (30000, 60000, 90000):
        sim = Simulation(situation=home(w))
        x += [float(sim.calculate('household_net_income', 2026)[0]), [round(float(v), 4) for v in sim.calculate('marginal_tax_rate', 2026)]]
    print('seconds', round(time.time() - s, 2), x, flush=True)
"""
for name, t in (("main", M), ("change", B), ("change without the hooks", N), ("change", B), ("main", M)):
    say("time at", name); run(t, TIME)
say("END")
