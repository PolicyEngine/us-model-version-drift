"""On a GitHub runner: the formula check of a local commit against its base, and the new cases on the base and on main."""
import os, pathlib, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for name in ("base", "main"):
    for tried in range(3):
        if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word(name)]).returncode:
            break
        time.sleep(20)
git("checkout", "-q", word("base"))
git("apply", "--index", str(F / "change.patch"))
print("is the commit's tree:", git("write-tree") == word("tree.txt"), flush=True)
git("-c", "user.name=test", "-c", "user.email=test@example.com", "commit", "-q", "-m", "change")
tip = git("rev-parse", "HEAD")
ENV = {**os.environ, "PYTHONPATH": os.pathsep.join([CORE, TREE])}
def run(code):
    return subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n" + code], env=ENV).returncode
print("##### formula check", flush=True)
code = run(f"sys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {word('base')!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())")
print("FORMULA CHECK rc", code, flush=True)
for name in ("base", "main"):
    git("checkout", "-q", word(name))
    print("##### the new cases on", name, word(name), flush=True)
    shutil.copy(F / "probe.yaml", f"{TREE}/policyengine_us/tests/policy/probe.yaml")
    run(f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, 'policyengine_us/tests/policy/probe.yaml')], {{'verbose': False}}))""")
    os.unlink(f"{TREE}/policyengine_us/tests/policy/probe.yaml")
sys.exit(0)
