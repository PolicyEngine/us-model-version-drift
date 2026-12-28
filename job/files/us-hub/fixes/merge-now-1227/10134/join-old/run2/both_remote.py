"""On a GitHub runner, for the join of 10134: base from GitHub, the local commit's patch, proof of the tree, then policyengine-core check-formulas against the base."""
import os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/formula-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD"); git("apply", "--index", str(F / "change.patch"))
have = git("write-tree"); print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"): sys.exit("another tree")
print("ran at", word("head"), flush=True)
code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {TREE!r}]
os.chdir({TREE!r})
from importlib.metadata import entry_points
ep = [e for e in entry_points(group='console_scripts') if e.name == 'policyengine-core'][0]
print('command', ep.value, flush=True)
sys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {word('base')!r}]
sys.exit(ep.load()())
"""
r = subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
print("FORMULA CHECK ended with", r, flush=True)
import runpy   # then the tests, in chunks
try:
    runpy.run_path("/w/us-hub/scripts/gh_run/batch_remote.py", run_name="__main__")
except SystemExit as e:
    print("TESTS ended with", e.code); sys.exit(e.code or r)
