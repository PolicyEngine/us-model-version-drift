"""On a GitHub runner: core's check-formulas for one joined commit (a patch on one main commit), and the one test file that changed after the test run."""
import os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
base = (F / "base").read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, "-c", "user.name=check", "-c", "user.email=check@example.invalid", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "-f", base); git("apply", "--index", str(F / "maryland.patch")); git("commit", "-q", "-m", "change")
print("##### tree", git("rev-parse", "HEAD^{tree}"), "expected", (F / "tree.txt").read_text().strip(), flush=True)
def core(label, *args):
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = ['policyengine-core', *{args!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"], capture_output=True, text=True)
    print((r.stdout + r.stderr)[-5000:], "\nDONE", label, "rc", r.returncode, flush=True)


CASES = "policyengine_us/tests/policy/baseline/gov/states/md/tca/md_tca_excluded_adult_child.yaml"
core("check-formulas", "check-formulas", "--base-ref", base)
core("the changed test file", "test", CASES, "-c", "policyengine_us")
git("apply", "--index", str(F / "without.patch"))
core("the same file without the repairs, which must fail", "test", CASES, "-c", "policyengine_us")
