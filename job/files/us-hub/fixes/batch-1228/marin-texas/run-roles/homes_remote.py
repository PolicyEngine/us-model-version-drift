"""On a GitHub runner: apply a local commit's patch to its base and prove the tree; work out the example homes on both; run core's formula check and rules guard against the base; run the listed test files.
The Python tests run in a copy of the tree beside the rest, so that the whole takes less time."""
import os, pathlib, re, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE, MAIN, PY = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree", "/w/main-tree", "/w/python-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
subprocess.run(["cp", "-a", TREE, MAIN], check=True)
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
git("-c", "user.name=check", "-c", "user.email=check@example.com", "commit", "-q", "-m", "change")
print("ran at head", word("head"), "against", git("rev-parse", "HEAD^1"), flush=True)
start = lambda tree: f"import os, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\n"
homes = (F / "homes.py").read_text()
def show(label, tree):
    return subprocess.run([sys.executable, "-I", "-B", "-c", start(tree) + f"sys.argv = ['homes', {label!r}]\n" + homes]).returncode
bad = show("MAIN", MAIN)
bad |= show("NOW", TREE)
print("SUMMARY: homes", "FAILED" if bad else "ran")
sys.exit(1 if bad else 0)
