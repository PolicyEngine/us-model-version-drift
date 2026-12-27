"""On a GitHub runner: six trees one after the other, then the counts."""
import os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)


def get(commit):
    for tried in range(3):
        if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", commit]).returncode: break
        time.sleep(20)
    git("checkout", "-q", "-f", "FETCH_HEAD"); git("clean", "-fdq")


run = lambda *argv: subprocess.run([sys.executable, "-I", "-B", *map(str, argv)], timeout=3000).returncode
bad = 0
for label, commit, patch in (("published", "published", None), ("main", "base", None), ("before", "base", "before"), ("now", "base", "now"), ("newer-main", "newer", None), ("newer-now", "newer", "newer-now")):
    get(word(f"count/{commit}.txt"))
    if patch:
        git("apply", "--index", str(F / f"count/{patch}.patch")); print("tree is the commit's:", git("write-tree") == word(f"count/{patch}-tree.txt"), flush=True)
    print("#####", label, word(f"count/{commit}.txt"), "+ change" if patch else "", flush=True); bad |= run(F / "count/amounts.py", CORE, TREE, F / "count", label)
bad |= run(F / "count/compare.py", F / "count"); sys.exit(bad)
