"""On a GitHub runner: rebuild a local commit of policyengine-us from its base and patch, prove its tree, and run core's check-formulas against the base."""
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
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
print("check of formulas at", word("head"), "against", word("base"), "core", CORE.rsplit("/", 1)[-1], flush=True)
code = f"import os, sys\nsys.path[:0] = [{CORE!r}]\nos.chdir({TREE!r})\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {word('base')!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
done = subprocess.run([sys.executable, "-I", "-B", "-c", code])
print("FORMULA CHECK exit code", done.returncode)
sys.exit(done.returncode)
