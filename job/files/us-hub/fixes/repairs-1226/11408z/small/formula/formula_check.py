"""On a GitHub runner: main's own two checks (rules guard, check-formulas) of the change on top of main, with the core version that main locks."""
import os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); D = pathlib.Path(os.environ["FORMDIR"]); T = "/w/formula-tree"; main = (D / "main").read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", T, "-c", "user.name=check", "-c", "user.email=check@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", T], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", T, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", main]).returncode: break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD"); git("apply", "--index", str(D / "fit.patch")); assert git("write-tree") == (D / "fit.tree").read_text().split()[0], "another tree"; git("commit", "-q", "-m", "the change on main")
bad = 0
for words in (["rules", "guard"], ["check-formulas"]):
    code = f"import sys, os; sys.path[:0] = [{CORE!r}, {T!r}]; os.chdir({T!r}); sys.argv = ['policyengine-core', *{words!r}, '--base-ref', 'HEAD^1']\nfrom importlib.metadata import version, distribution\nd = distribution('policyengine-core'); print('core', d.version, 'base', {main!r}, flush=True)\nsys.exit(next(e for e in d.entry_points if e.name == 'policyengine-core').load()())"
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True); print("#####", *words, "code", r.returncode); print((r.stdout + r.stderr)[-6000:], flush=True); bad |= bool(r.returncode)
print("SUMMARY:", "FAILED" if bad else "passed"); sys.exit(bad)
