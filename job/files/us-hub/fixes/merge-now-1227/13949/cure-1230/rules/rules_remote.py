"""On a GitHub runner: core's rules guard, check-formulas and check-usage for local commits, each joined with the same main commit."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/rules-tree"
BASE = (F / "base").read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", BASE]).returncode:
        break
    time.sleep(20)
CLI = f"""import sys
from importlib.metadata import distributions
entry = [e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == "policyengine-core"][0]
sys.argv[0] = "policyengine-core"
sys.exit(entry.load()())"""
bad = []
for line in (F / "cases.txt").read_text().splitlines():
    name, tree = line.split()
    git("checkout", "-q", "-f", "--detach", BASE)
    git("clean", "-fdq")
    git("apply", "--index", str(F / f"{name}.patch"))
    have = git("write-tree")
    print("#####", name, "tree", have, "is the wanted tree:", have == tree, flush=True)
    if have != tree:
        bad.append(name + " tree")
        continue
    git("-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "state")
    for command in (["rules", "guard"], ["check-formulas"], ["check-usage"]):
        done = subprocess.run([sys.executable, "-c", CLI, *command, "--base-ref", BASE], cwd=TREE, env={**os.environ, "PYTHONPATH": os.pathsep.join([CORE, TREE])}, capture_output=True, text=True)
        print("$", *command, "exit", done.returncode)
        print((done.stdout + done.stderr)[-6000:], flush=True)
        if done.returncode:
            bad.append(name + " " + " ".join(command))
print("SUMMARY: RULES", "FAILED " + "; ".join(bad) if bad else "passed")
sys.exit(1 if bad else 0)
