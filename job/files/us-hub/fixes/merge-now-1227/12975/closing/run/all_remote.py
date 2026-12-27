"""On a GitHub runner: the named test files at the commit, then core's formula check and rules guard against its base, then the count of made-up families on the base, without the last repair and at the commit."""
import os, pathlib, runpy, subprocess, sys

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
ends = {}
try:
    runpy.run_path(os.environ["LOCALREMOTE"], run_name="__main__")
    ends["tests"] = 0
except SystemExit as end:
    ends["tests"] = end.code
print("##### tests ended with", ends["tests"], flush=True)
git("-c", "user.name=check", "-c", "user.email=check@example.com", "commit", "-q", "--no-verify", "-m", "change")
print("committed tree is the commit's tree:", git("rev-parse", "HEAD^{tree}") == word("tree.txt"), flush=True)
for command in (["check-formulas"], ["rules", "guard"]):
    code = f"""import sys, os
sys.path[:0] = [{CORE!r}, {TREE!r}]
os.chdir({TREE!r})
from importlib.metadata import distributions
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', *{command!r}, '--base-ref', {word('base')!r}]
sys.exit(entry.load()())"""
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    ends[" ".join(command)] = r.returncode
    print("#####", " ".join(command), "rc", r.returncode)
    print((r.stdout + r.stderr)[-3000:], flush=True)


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
