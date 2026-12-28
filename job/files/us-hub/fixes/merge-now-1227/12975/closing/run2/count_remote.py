"""On a GitHub runner: the count of made-up families on the base, without the last repair and at the commit."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
ends = {}
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
git("apply", "--index", str(F / "change.patch"))
print("ran at head", word("head"), "tree is the commit's tree:", git("write-tree") == word("tree.txt"), flush=True)
git("-c", "user.name=check", "-c", "user.email=check@example.com", "commit", "-q", "--no-verify", "-m", "change")


def count(state):
    code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = ['count', {state!r}]\n" + (F / "count.py").read_text()
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    ends["count " + state] = r.returncode
    print("#####", state, "rc", r.returncode)
    print(r.stdout[-60000:] + (r.stderr[-3000:] if r.returncode else ""), flush=True)


count("NOW")
git("checkout", "-q", "-f", "HEAD^1")
count("MAIN")
git("apply", "--index", str(F / "prior.patch"))
print("the state without the repair is its commit's tree:", git("write-tree") == word("prior-tree.txt"), flush=True)
count("BEFORE")
count("compare")
print("SUMMARY of all parts:", ends)
sys.exit(1 if any(ends.values()) else 0)
