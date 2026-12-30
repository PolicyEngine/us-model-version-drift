"""On a GitHub runner: core's three rule checks (rules guard, check-formulas, check-usage) for local commits, against the main commit each branch starts from."""
import os, pathlib, subprocess, sys

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/rules-tree"
git = lambda *a: subprocess.run(["git", "-C", TREE, "-c", "user.name=t", "-c", "user.email=t@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
bad = []
for line in (F / "list.txt").read_text().splitlines():
    number, base, main, tree = line.split()
    for commit in (base, main):
        git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", commit)
    git("checkout", "-q", "-f", base)
    git("apply", "--index", str(F / f"{number}.patch"))
    same = git("write-tree") == tree
    git("reset", "-q", "--soft", main)   # as in the pull request's check: one commit on top of main, compared with HEAD^1
    git("commit", "-q", "-m", "change")
    print("#####", number, "is the commit's tree:", same, flush=True)
    for command in (["rules", "guard"], ["check-formulas"], ["check-usage"]):
        argv = ["policyengine-core", *command, "--base-ref", "HEAD^1"]
        done = subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nsys.argv = {argv!r}\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"], cwd=TREE, capture_output=True, text=True)
        text = (done.stdout + done.stderr).splitlines()
        print(number, " ".join(command), "code", done.returncode, flush=True)
        if done.returncode == 2:
            print("\n".join(l[:300] for l in text[-6:]), flush=True)
        print("\n".join(l[:400] for l in text if "  - [" in l or "rules:" in l or "Error" in l or "private-names" in l or "stored-values" in l), flush=True)
        if done.returncode or not same:
            bad.append(f"{number} {' '.join(command)}")
print("RULES:", "FAILED " + ", ".join(bad) if bad else "all passed")
sys.exit(1 if bad else 0)
