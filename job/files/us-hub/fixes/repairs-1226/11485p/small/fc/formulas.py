"""formulas.py, on a GitHub runner: the formula check of policyengine-core 3.54.0 on the change on top of main, against main."""
import os, pathlib, subprocess, sys
F = pathlib.Path(os.environ["PROBEDIR"]); T = pathlib.Path("/w/three/tree"); T.mkdir(parents=True, exist_ok=True); V = "/w/three/core354"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", T, *a], check=True, capture_output=True, text=True).stdout.strip()
git("init", "-q"); main = word("main.txt"); git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", main); git("checkout", "-q", "FETCH_HEAD")
git("apply", "--index", str(F / "change.patch")); git("-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "change on main"); print("main", main, "| tree with the change", git("rev-parse", "HEAD^{tree}"), flush=True)
print(git("diff", "--stat", "HEAD^", "HEAD"))
subprocess.run(["uv", "venv", "-q", "--python", "3.13", V], check=True); subprocess.run(["uv", "pip", "install", "-q", "--python", V + "/bin/python", "policyengine-core==3.54.0"], check=True)
print(subprocess.run(["uv", "pip", "show", "--python", V + "/bin/python", "policyengine-core"], capture_output=True, text=True).stdout.splitlines()[:2], flush=True)
r = subprocess.run([V + "/bin/policyengine-core", "check-formulas", "--base-ref", main], cwd=T, capture_output=True, text=True); print(r.stdout[-6000:]); print(r.stderr[-3000:]); print("SUMMARY: check-formulas exit", r.returncode); sys.exit(r.returncode)
