"""On a GitHub runner: household cases on main, then the shared formula check for the local commit against main."""
import os, pathlib, shutil, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
run = lambda code: subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n" + code]).returncode
shutil.copy(F / "mainprobe.yaml", f"{TREE}/policyengine_us/tests/policy/probe.yaml")
print("ran at base", word("base"), flush=True)
r1 = run(f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, 'policyengine_us/tests/policy/probe.yaml')], {{'verbose': False}}))""")
print("SUMMARY main cases:", "passed" if r1 == 0 else f"FAILED ({r1})", flush=True)
os.remove(f"{TREE}/policyengine_us/tests/policy/probe.yaml")
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
git("-c", "user.name=check", "-c", "user.email=check@example.com", "commit", "-q", "-m", "change")
r2 = run("""from policyengine_core.scripts.policyengine_command import main
sys.argv = ['policyengine-core', 'check-formulas', '--base-ref', 'HEAD^1']
sys.exit(main())""")
print("SUMMARY formula check:", "passed" if r2 == 0 else f"FAILED ({r2})", flush=True)
sys.exit(1 if r1 or r2 else 0)
