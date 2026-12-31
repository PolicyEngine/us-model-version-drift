"""On a GitHub runner: apply a local commit's patch to its public base commit and run core's formula check against that base."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
subprocess.run(["git", "init", "-q", TREE], check=True)
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
git("apply", "--index", str(F / "change.patch"))
print("is the commit's tree:", git("write-tree") == word("tree.txt"), flush=True)
code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {TREE!r}]
os.chdir({TREE!r})
from policyengine_core.scripts.policyengine_command import main
sys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {word("base")!r}]
sys.exit(main())"""
r = subprocess.run([sys.executable, "-I", "-B", "-c", code], env={**os.environ, "PYTHONPATH": os.pathsep.join([CORE, TREE])}).returncode
print("SUMMARY: check-formulas returned", r)
sys.exit(r)
