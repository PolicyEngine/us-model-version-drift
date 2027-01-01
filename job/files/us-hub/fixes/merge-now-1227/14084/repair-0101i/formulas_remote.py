"""On a GitHub runner: fetch main, apply the joined change, prove the tree, and run core's three lint commands against main as the pull request's own check does."""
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
have = git("write-tree"); print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
git("-c", "user.name=check", "-c", "user.email=check@example.com", "commit", "-q", "-m", "check")
bad = 0
for args in (["check-formulas"], ["check-usage"], ["rules", "guard"]):
    code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = ['policyengine-core', *{args!r}, '--base-ref', {word('base')!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], env={**os.environ, "PYTHONPATH": os.pathsep.join([CORE, TREE])}, capture_output=True, text=True)
    print("#####", " ".join(args), "rc", r.returncode, "\n" + (r.stdout + r.stderr)[-2500:], flush=True); bad |= r.returncode
print("SUMMARY:", "FAILED" if bad else "passed"); sys.exit(1 if bad else 0)
