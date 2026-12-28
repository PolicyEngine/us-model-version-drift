"""On a GitHub runner: the homes of the description at a main commit, at the pull request's commit and at a local commit whose tree is proven."""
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


def start(name, T, part):
    code = f"import os, sys, runpy\nsys.path[:0] = [{CORE!r}, {T!r}]\nos.chdir({T!r})\nsys.argv = ['homes', '/tmp/{name}-{part}.json']\nrunpy.run_path({str(F / ('homes_' + part + '.py'))!r}, run_name='__main__')"
    return subprocess.Popen([sys.executable, "-I", "-B", "-c", code])


import json
trees = {name: tree(name, commit) for name, commit in (("main", word("base")), ("before", word("before")), ("now", word("base")))}
print("main", word("base"), "| before", word("before"), "| now", word("head"), flush=True)
rows, bad = {}, 0
for part in "abc":
    runs = {name: start(name, T, part) for name, T in trees.items()}
    if [name for name, run in runs.items() if run.wait()]:
        sys.exit("the homes didn't run at every commit")
    for name in runs:
        for key, value in json.load(open(f"/tmp/{name}-{part}.json")).items():
            rows.setdefault(f"{part} {key}", {})[name] = value
show = lambda v: v[0][:60] if len(v) == 1 else f"{v[0]} ({v[1]}) {v[2]:g}"
print("home | main: April (size) year | before | now")
for key, v in rows.items():
    moved = len(v["now"]) == 1 or len(v["before"]) == 1 or v["now"][0] != v["before"][0] or v["now"][2] != v["before"][2]
    bad += len(v["now"]) == 1
    print("MOVED" if moved else "same ", key, "|", show(v["main"]), "|", show(v["before"]), "|", show(v["now"]))
print("SUMMARY:", len(rows), "homes,", bad, "errors now")
sys.exit(1 if bad else 0)
