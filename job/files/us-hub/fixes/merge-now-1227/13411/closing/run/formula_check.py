"""On a GitHub runner: apply the change to its base commit and run policyengine-core check-formulas against that base."""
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
git("checkout", "-q", "FETCH_HEAD")
git("apply", "--index", str(F / "change.patch"))
print("tree is the commit's tree:", git("write-tree") == word("tree.txt"), flush=True)
git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "change")
code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {word('base')!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
r = subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
print("SUMMARY: check-formulas rc", r)
sys.exit(r)
