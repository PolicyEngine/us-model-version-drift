"""On a GitHub runner: the repository's three source checks (rules guard, check-formulas, check-usage) for a commit that is only in the local store, against its main. Nothing is calculated."""
import os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/check-tree"
word = lambda n: (F / n).read_text().split()[0]
ENV = {**os.environ, "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.com", "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.com", "PYTHONPATH": os.pathsep.join([CORE, TREE])}
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True, env=ENV).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD"); git("apply", "--index", str(F / "change.patch")); have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"): sys.exit("another tree")
git("commit", "-q", "-m", "check"); bad = 0
for command in (["rules", "guard"], ["check-formulas"], ["check-usage"]):
    code = f"import sys; sys.argv = ['policyengine-core', *{command!r}, '--base-ref', {word('base')!r}]; from policyengine_core.scripts.policyengine_command import main; sys.exit(main())"
    t = time.time(); r = subprocess.run([sys.executable, "-B", "-c", code], cwd=TREE, env=ENV, capture_output=True, text=True); out = r.stdout + r.stderr
    print("#####", *command, "rc", r.returncode, round(time.time() - t), "s"); print("\n".join(l[:600] for l in out.split("\n") if "note: " in l or "new" in l or "rule" in l or r.returncode)[-5000:], flush=True); bad |= r.returncode
print("CHECKS", "FAILED" if bad else "passed", flush=True)
sys.exit(1 if bad else 0)
