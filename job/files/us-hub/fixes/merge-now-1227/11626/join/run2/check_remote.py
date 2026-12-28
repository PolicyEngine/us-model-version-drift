"""On a GitHub runner: the shared formula checks on the joined commit against the main commit that it joins."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, HEAD = pathlib.Path(os.environ["PROBEDIR"]), "/w/tree-head"
word = lambda n: (F / n).read_text().split()[0]
def git(*a): return subprocess.run(["git", "-C", HEAD, "-c", "user.name=t", "-c", "user.email=t@example.org", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", HEAD], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", HEAD, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD"); git("apply", "--index", str(F / "change.patch"))
same = git("write-tree") == word("tree.txt"); print("is the commit's tree:", same, flush=True)
git("commit", "-q", "-m", "joined"); print("ran at", word("head"), "against", word("base"), flush=True)
bad = not same
for words in (["rules", "guard"], ["check-formulas"]):
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {HEAD!r}]\nos.chdir({HEAD!r})\nfrom policyengine_core.scripts.policyengine_command import main\nsys.argv = ['policyengine-core', *{words!r}, '--base-ref', 'HEAD^1']\nsys.exit(main())"]).returncode
    print("#####", " ".join(words), "exit", r, flush=True); bad |= r != 0
print("SUMMARY:", "FAILED" if bad else "passed"); sys.exit(1 if bad else 0)
