"""On a GitHub runner: policyengine-core check-formulas for a commit that is only in the local store. Base from GitHub, the change as a patch, proof of the tree."""
import os, pathlib, subprocess, sys
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(os.environ["PROBEDIR"]); TREE = "/w/formulas-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")], check=True)
git("checkout", "-q", "FETCH_HEAD"); git("apply", "--index", str(F / "change.patch")); have = git("write-tree"); print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"): sys.exit("another tree")
git("-c", "user.name=check", "-c", "user.email=check@example.org", "commit", "-q", "-m", "change"); print("ran at", word("head"), flush=True)
code = f"import sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {word('base')!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
r = subprocess.run([sys.executable, "-B", "-c", code], cwd=TREE, env={**os.environ, "PYTHONPATH": os.pathsep.join([CORE, TREE])}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
print(r.stdout[-5000:]); print("CHECK-FORMULAS rc", r.returncode, "passed" if not r.returncode else "FAILED"); sys.exit(r.returncode)
