"""On a GitHub runner: core's formula check and rules guard for the exact commit against the main commit that it holds."""
import importlib.metadata, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, NEW = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", NEW, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
print("core", next(d.version for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core"), flush=True)
subprocess.run(["git", "init", "-q", NEW], check=True)
for name in ("base", "held"):
    for tried in range(3):
        if not subprocess.run(["git", "-C", NEW, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word(name)]).returncode:
            break
        time.sleep(20)
git("checkout", "-q", word("base"))
git("apply", "--index", str(F / "change.patch"))
tree = git("write-tree"); print("tree", tree, "is the commit's tree:", tree == word("tree.txt"), flush=True)
if tree != word("tree.txt"):
    sys.exit("another tree")
commit = git("commit-tree", tree, "-p", word("held"), "-m", "the change"); git("checkout", "-q", commit)
print("ran at", word("head"), "against", word("held"), "files", git("diff", "--stat", word("held"), "HEAD").splitlines()[-1], flush=True)
bad = []
for command in (["check-formulas"], ["rules", "guard"]):
    code = f"""import sys, os
sys.path[:0] = [{CORE!r}, {NEW!r}]
os.chdir({NEW!r})
from importlib.metadata import distributions
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', *{command!r}, '--base-ref', {word('held')!r}]
sys.exit(entry.load()())"""
    result = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    print("#####", " ".join(command), "rc", result.returncode); print((result.stdout + result.stderr)[-6000:], flush=True)
    if result.returncode:
        bad.append(command[0])
print("SUMMARY: run complete |", "FAILED: " + ", ".join(bad) if bad else "all passed", flush=True)
sys.exit(1 if bad else 0)
