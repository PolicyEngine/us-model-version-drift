"""On a GitHub runner: fetch a base commit, apply a local commit's patch, prove that the tree is that commit's, and run core's three rule checks against the base, as the pull request's validation job does."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, "-c", "user.name=test", "-c", "user.email=test@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
git("commit", "-q", "-m", "change")
print("ran at", word("head"), "against", git("rev-parse", "HEAD^1"), flush=True)
bad = 0
for args in (["rules", "guard"], ["check-usage"], ["check-formulas"]):
    argv = ["policyengine-core", *args, "--base-ref", "HEAD^1"]
    print("#####", *argv, flush=True)
    code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = {argv!r}\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], cwd=TREE, env={**os.environ, "PYTHONPATH": os.pathsep.join([CORE, TREE])}).returncode
    print("exit", r, flush=True); bad |= bool(r)
print("SUMMARY: rules", "FAILED" if bad else "passed")
sys.exit(bad)
