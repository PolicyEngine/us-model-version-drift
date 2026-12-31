"""On a GitHub runner: rebuild the start commit's tree and the new commit's tree from a base commit on GitHub, prove both trees, and run core's formula check of the new one against the start one."""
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
made = {}
for name in ("start", "head"):
    git("apply", "--index", str(F / f"{name}.patch"))
    have = git("write-tree")
    print(name, "tree", have, "is the commit's tree:", have == word(f"{name}.tree.txt"), flush=True)
    if have != word(f"{name}.tree.txt"):
        sys.exit("another tree")
    git("-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", name)
    made[name] = git("rev-parse", "HEAD")
print("ran at", word("head"), "against", word("start"), flush=True)
bad = 0
for c in (["check-formulas"], ["check-usage"]):
    argv = ["policyengine-core", *c, "--base-ref", made["start"]]
    code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = {argv!r}\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
    print("#####", *c, flush=True)
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], env={**os.environ, "PYTHONPATH": os.pathsep.join([CORE, TREE])}).returncode
    print("#####", *c, "rc", r, flush=True)
    bad |= bool(r)
print("SUMMARY: rules", "FAILED" if bad else "passed")
sys.exit(bad)
