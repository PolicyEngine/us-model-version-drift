"""On a GitHub runner: fetch a base commit, apply a local commit's patch, prove the tree, commit it there and run the formula, usage and registry checks against the base."""
import os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD"); git("apply", "--index", str(F / "change.patch")); have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"): sys.exit("another tree")
git("-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-q", "-m", "check")
bad = 0
for args in (["check-formulas", "--base-ref", word("base")], ["check-usage", "--base-ref", word("base")], ["rules", "guard", "--base-ref", word("base")]):
    code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = ['policyengine-core', *{args!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": os.pathsep.join([CORE, TREE])}, timeout=1500)
    print("#####", " ".join(args), "rc", r.returncode, flush=True); print((r.stdout + r.stderr).replace(TREE + "/", "")[-3500:], flush=True); bad |= r.returncode != 0
print("CHECKS", "FAILED" if bad else "passed"); sys.exit(bad)
