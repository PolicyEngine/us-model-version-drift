"""On a GitHub runner: fetch the base commit, run repro_cases.py on it, apply the change, prove its tree, and run it again."""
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
def run(label):
    code = f"import os, sys, runpy\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = ['repro_cases.py', {label!r}]\nrunpy.run_path({str(F / 'repro_cases.py')!r}, run_name='__main__')"
    return subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
print("core", CORE.rsplit("-", 1)[-1], "MAIN at", word("base"), flush=True)
r = run("MAIN")
git("apply", "--index", str(F / "change.patch"))
print("NOW is the commit's tree:", git("write-tree") == word("tree.txt"), word("head"), flush=True)
r |= run("NOW")
sys.exit(r)
