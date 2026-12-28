"""On a GitHub runner: the made-up homes at a main commit, at the pull request's commit and at a local commit whose tree is proven, against the hand rule."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
word = lambda n: (F / n).read_text().split()[0]


def tree(name, commit):
    T = f"/w/tree-{name}"
    git = lambda *a: subprocess.run(["git", "-C", T, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", T], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", T, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", commit]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if name == "now":
        git("apply", "--index", str(F / "change.patch"))
        have = git("write-tree")
        print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
        if have != word("tree.txt"):
            sys.exit("another tree")
    return T


def start(name, T):
    code = f"import os, sys, runpy\nsys.path[:0] = [{CORE!r}, {T!r}]\nos.chdir({T!r})\nsys.argv = ['homes', '/tmp/{name}.json']\nrunpy.run_path({str(F / 'homes.py')!r}, run_name='__main__')"
    return subprocess.Popen([sys.executable, "-I", "-B", "-c", code])


runs = {name: start(name, tree(name, commit)) for name, commit in (("main", word("base")), ("before", word("before")), ("now", word("base")))}
print("main", word("base"), "| before", word("before"), "| now", word("head"), flush=True)
if [name for name, run in runs.items() if run.wait()]:
    sys.exit("the homes didn't run at every commit")
code = f"import sys, runpy\nsys.path.insert(0, {str(F)!r})\nsys.argv = ['compare', '/tmp/main.json', '/tmp/before.json', '/tmp/now.json']\nrunpy.run_path({str(F / 'compare.py')!r}, run_name='__main__')"
sys.exit(subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode)
