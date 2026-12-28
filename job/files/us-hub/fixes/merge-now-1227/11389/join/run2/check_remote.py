"""On a GitHub runner: the shared formula check and the rules guard on the joined commit, against main."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, HEAD, BASE = pathlib.Path(os.environ["PROBEDIR"]), "/w/tree-head", "/w/tree-base"
word = lambda n: (F / n).read_text().split()[0]
def git(tree, *a): return subprocess.run(["git", "-C", tree, "-c", "user.name=t", "-c", "user.email=t@example.org", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", HEAD], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", HEAD, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    time.sleep(20)
git(HEAD, "checkout", "-q", "FETCH_HEAD"); git(HEAD, "worktree", "add", "-q", "--detach", BASE, "HEAD")
git(HEAD, "apply", "--index", str(F / "change.patch"))
print("is the commit's tree:", git(HEAD, "write-tree") == word("tree.txt"), flush=True)
git(HEAD, "commit", "-q", "-m", "joined"); print("ran at", word("head"), "against", word("base"), flush=True)
def run(tree, code): return subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\n" + code]).returncode
bad = 0
for words in (["rules", "guard"], ["check-formulas"]):
    r = run(HEAD, f"from policyengine_core.scripts.policyengine_command import main\nsys.argv = ['policyengine-core', *{words!r}, '--base-ref', 'HEAD^1']\nsys.exit(main())")
    print("#####", " ".join(words), "exit", r, flush=True); bad |= r != 0
print("SUMMARY:", "FAILED" if bad else "passed"); sys.exit(1 if bad else 0)
