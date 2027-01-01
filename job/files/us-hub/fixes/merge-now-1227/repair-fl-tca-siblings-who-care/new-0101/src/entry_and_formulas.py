"""On a GitHub runner: compare_remote.py for the homes with a filing entry, then Core's formula check at the change against main."""
import os, pathlib, subprocess, sys
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"]); base = (F / "base").read_text().split()[0]
compare = next(p for p in (pathlib.Path(__file__).resolve().parents[5] / "scripts/gh_run/compare_remote.py", pathlib.Path("/w/us-hub/scripts/gh_run/compare_remote.py")) if p.exists())
r = subprocess.run([sys.executable, "-B", str(compare)], env={**os.environ, "PYTHONPATH": CORE}); print("compare ended with", r.returncode, flush=True)
T = "/w/compare/now"; subprocess.run(["git", "-C", T, "-c", "user.name=test", "-c", "user.email=test", "commit", "-q", "-m", "change"], check=True)
code = f"import sys\nsys.path[:0] = [{CORE!r}, {T!r}]\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {base!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
d = subprocess.run([sys.executable, "-B", "-c", code], cwd=T, env={**os.environ, "PYTHONPATH": os.pathsep.join([CORE, T])}, capture_output=True, text=True)
print("##### FORMULA CHECK"); print((d.stdout + d.stderr)[-3500:]); print("formula check ended with", d.returncode); sys.exit(r.returncode or d.returncode)
