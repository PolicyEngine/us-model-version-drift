"""On a GitHub runner: policyengine-core's formula and rules checks on the joined commit against its main commit, then the named tests."""
import os, pathlib, runpy, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/check-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
git("apply", "--index", str(F / "change.patch"))
print("check tree is the commit's tree:", git("write-tree") == word("tree.txt"), flush=True)
git("-c", "user.name=test", "-c", "user.email=test@example.com", "commit", "-q", "-m", "change")
bad = 0
for words in (["check-formulas", "--base-ref", word("base")], ["rules", "guard", "--base-ref", word("base")]):
    code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = ['policyengine-core', *{words!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
    print("CHECK:", " ".join(words), "gave", r, flush=True)
    bad |= r != 0
try:
    runpy.run_path("/w/us-hub/scripts/gh_run/local_remote.py", run_name="__main__")
except SystemExit as stop:
    bad |= bool(stop.code)
print("SUMMARY: all", "FAILED" if bad else "passed", flush=True)
sys.exit(1 if bad else 0)
