"""On a GitHub runner: fetch the base commit, run repro_cases.py and count_cases.py on it, apply the change, prove its tree, and run both again. One calculation at a time; only counts and texts are printed."""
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


def run(script, *args):
    code = f"import os, sys, runpy\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = [{script!r}, *{args!r}]\nrunpy.run_path({str(F / script)!r}, run_name='__main__')"
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
    if done:
        sys.exit(done)


print("core", CORE.rsplit("-", 1)[-1], "MAIN at", word("base"), flush=True)
run("repro_cases.py", "MAIN")
run("count_cases.py", "draw", "/w/count-main.json")
git("apply", "--index", str(F / "change.patch"))
same = git("write-tree") == word("tree.txt")
print("NOW is the commit's tree:", same, word("head"), flush=True)
if not same:
    sys.exit("another tree")
run("repro_cases.py", "NOW")
run("count_cases.py", "draw", "/w/count-now.json")
run("count_cases.py", "compare", "/w/count-main.json", "/w/count-now.json")
print("ALL DONE", flush=True)
