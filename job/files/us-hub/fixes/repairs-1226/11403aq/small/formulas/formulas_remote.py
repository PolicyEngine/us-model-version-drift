"""On a GitHub runner: core's formula check of main (policyengine-core 3.54.0) for each part in jobs.tsv, against the part's base commit. Prints all that it says."""
import os, pathlib, subprocess, sys, time
F = pathlib.Path(os.environ["PROBEDIR"])
env = {k: v for k, v in os.environ.items() if not k.startswith(("UV_", "PYTHON"))}
for name in [line.split()[0] for line in (F / "jobs.tsv").read_text().splitlines()]:
    word, tree = lambda n: (F / name / n).read_text().split()[0], f"/w/check-{name}"
    git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD"); git("apply", "--index", str(F / name / "change.patch")); assert git("write-tree") == word("tree.txt"), "another tree"
    git("-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "state")
    for command in (["rules", "guard"], ["check-formulas"]):
        c = subprocess.run(["uvx", "-q", "--from", "policyengine-core==3.54.0", "policyengine-core", *command, "--base-ref", word("base")], cwd=tree, env=env, capture_output=True, text=True)
        print(f"##### {name} ({word('head')} on {word('base')[:10]}): {' '.join(command)}: rc {c.returncode}\n{c.stdout}\n--- stderr\n{c.stderr}", flush=True)
print("ALL DONE")
