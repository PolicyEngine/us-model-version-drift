"""On a GitHub runner: check out the merge base, commit the whole change on top of it, and run the locked core's formula check against the merge base."""
import os, pathlib, subprocess, sys, time

C = pathlib.Path(os.environ["COUNTDIR"]); W = pathlib.Path("/w/tmp/formulas"); t = W / "tree"; t.mkdir(parents=True, exist_ok=True)
word = lambda n: (C / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", str(t), "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
base = word("c_main.txt")
git("init", "-q")
for _ in range(3):
    if not subprocess.run(["git", "-C", str(t), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode: break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD"); git("apply", "--index", str(C / "whole.patch")); assert git("write-tree") == word("new_tree.txt"), "another tree"
git("commit", "-q", "-m", "the change"); print("tree", word("new_tree.txt"), "on", git("rev-parse", "HEAD^"), flush=True)
core = W / "core"; lock = (t / "uv.lock").read_text().split('name = "policyengine-core"\nversion = "')[1].split('"')[0]
subprocess.run(["uv", "pip", "install", "-q", "--python", sys.executable, "--no-deps", "--target", str(core), f"policyengine-core=={lock}"], check=True)
done = subprocess.run([sys.executable, "-I", "-B", "-c", f"""import os, sys
sys.path[:0] = [{str(core)!r}, {str(t)!r}]
os.chdir({str(t)!r})
from importlib.metadata import distribution
sys.argv = ["policyengine-core", "check-formulas", "--base-ref", {base!r}]
sys.exit(next(e for e in distribution("policyengine-core").entry_points if e.name == "policyengine-core").load()())"""], capture_output=True, text=True)
print(f"FORMULAS core {lock} check-formulas --base-ref {base}: rc {done.returncode}\n" + (done.stdout + done.stderr)[-5000:])
sys.exit(done.returncode)
