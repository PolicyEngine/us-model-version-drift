"""On a GitHub runner: made-up homes on main and on the change joined with it."""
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


def part(state):
    code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = ['homes', {state!r}]\n" + (F / "homes.py").read_text()
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    ends[state] = r.returncode
    print("#####", state, "rc", r.returncode)
    print(r.stdout[-90000:] + (r.stderr[-4000:] if r.returncode else ""), flush=True)


part("MAIN")
part("TWIN")
git("apply", "--index", str(F / "change.patch"))
print("ran at", word("head"), "tree is the commit's tree:", git("write-tree") == word("tree.txt"), flush=True)
part("NOW")
part("compare")
print("SUMMARY of all parts:", ends)
sys.exit(1 if any(ends.values()) else 0)
