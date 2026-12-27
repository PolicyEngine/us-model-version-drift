"""On a GitHub runner: the formula check of policyengine-core 3.54.0 on the commit, against main's commit that the branch starts from. Prints all that it says."""
import os, pathlib, subprocess, sys, time
F = pathlib.Path(os.environ["PROBEDIR"]); T = "/w/check-tree"
env = {k: v for k, v in os.environ.items() if not k.startswith(("UV_", "PYTHON"))}
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", T, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", T], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", T, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD"); git("apply", "--index", str(F / "change.patch")); assert git("write-tree") == word("tree.txt"), "another tree"
git("-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "state"); bad = 0
for command in (["rules", "guard"], ["check-formulas"]):
    c = subprocess.run(["uvx", "-q", "--from", "policyengine-core==3.54.0", "policyengine-core", *command, "--base-ref", word("base")], cwd=T, env=env, capture_output=True, text=True); bad |= c.returncode
    print(f"##### {word('head')} on {word('base')}: {' '.join(command)}: rc {c.returncode}\n{c.stdout[-6000:]}\n--- stderr\n{c.stderr[-3000:]}", flush=True)
print("SUMMARY: formula check", "FAILED" if bad else "passed"); sys.exit(1 if bad else 0)
