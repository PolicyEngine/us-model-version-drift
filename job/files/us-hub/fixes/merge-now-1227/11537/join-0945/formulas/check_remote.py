"""On a GitHub runner: fetch the main commit, apply the change's patch, prove the tree, and run policyengine-core check-formulas against that main commit."""
import os, pathlib, subprocess, sys, time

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
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
print("is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {TREE!r}]
os.chdir({TREE!r})
sys.argv = ["policyengine-core", "check-formulas", "--base-ref", {word("base")!r}]
from policyengine_core.scripts.policyengine_command import main
sys.exit(main())"""
r = subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
print("SUMMARY: check-formulas rc", r)
sys.exit(r)
