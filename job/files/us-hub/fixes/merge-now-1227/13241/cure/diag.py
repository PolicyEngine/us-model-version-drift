"""On a GitHub runner: how long one calculation over the default dataset takes on main, before and after an edit, and whether the edit changes an amount."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"]) / "ws"
MAIN = "4a9de59244b371f50fd1eb147ad3602e6ba710fe"
OUT = pathlib.Path("/w/tmp/diag"); OUT.mkdir(parents=True, exist_ok=True)
say = lambda *a: print(*a, flush=True)


def git(tree, *a, **k):
    return subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True, **k).stdout.strip()


pathlib.Path("/w/t").mkdir()
subprocess.run(["git", "init", "-q", "/w/t/main"], check=True)
git("/w/t/main", "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", MAIN)
git("/w/t/main", "checkout", "-q", "FETCH_HEAD")
for name in ("head", "cand", "candC"):
    git("/w/t/main", "worktree", "add", "-q", "--detach", f"/w/t/{name}", MAIN)
    git(f"/w/t/{name}", "apply", "--index", str(F / f"{name}.patch"))
    say(name, "tree as in the store:", git(f"/w/t/{name}", "write-tree") == (F / f"{name}.tree.txt").read_text().strip())


def start(kind, tree, limit):
    log = open(OUT / f"{kind}-{tree}.log", "w")
    env = dict(os.environ, HF_HUB_OFFLINE="0", HF_DATASETS_OFFLINE="0", HF_HOME="/w/tmp/hf", LIMIT=str(limit), KIND=kind, TREE=tree, OUT=str(OUT))
    code = f"import os,sys\nsys.path[:0]=[{CORE!r},'/w/t/{tree}']\nos.chdir('/w/t/{tree}')\nexec(compile(open({str(F / 'child.py')!r}).read(),'child.py','exec'))"
    return subprocess.Popen([sys.executable, "-I", "-B", "-c", code], env=env, stdout=log, stderr=subprocess.STDOUT), time.time()


def finish(job, kind, tree, limit):
    process, began = job
    try:
        code = process.wait(timeout=limit + 120)
    except subprocess.TimeoutExpired:
        process.kill(); code = "killed"
    text = (OUT / f"{kind}-{tree}.log").read_text(errors="replace")
    say(f"\n######## {kind} {tree}: exit {code} after {time.time() - began:.0f} s\n" + text[-14000:])


for tree, limit in (("candC", 1100), ("cand", 900), ("main", 600)):
    finish(start("full", tree, limit), "full", tree, limit)
jobs = {tree: start("small", tree, 1500) for tree in ("head", "cand", "candC")}
for tree, job in jobs.items():
    finish(job, "small", tree, 1500)

import numpy as np

for other in ("cand", "candC"):
    try:
        a, b = np.load(OUT / "small-head.npz"), np.load(OUT / f"small-{other}.npz")
        differ = 0
        for key in a.files:
            x, y = a[key], b[key]
            same = np.array_equal(x, y)
            differ += not same
            if not same:
                say("DIFFERS", key, int((x != y).sum()), "largest", float(np.abs(x.astype(float) - y.astype(float)).max()))
        say(other, "compared", len(a.files), "arrays, same names:", sorted(a.files) == sorted(b.files), "differ:", differ)
    except Exception as error:
        say(other, "no comparison:", repr(error))
