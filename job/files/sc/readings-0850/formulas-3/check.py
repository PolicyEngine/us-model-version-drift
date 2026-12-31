"""On a GitHub runner: check-formulas of whole branches against their main commit."""
import os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["LISTDIR"])
bad = 0
for line in (F / "list.txt").read_text().splitlines():
    name, base, commit = line.split()
    T = "/w/cf-" + name
    git = lambda *a: subprocess.run(["git", "-C", T, "-c", "user.name=t", "-c", "user.email=t@example.org", *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", T], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", T, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD"); git("apply", "--index", str(F / (name + ".patch"))); git("commit", "-q", "-m", "change")
    print("#####", name, commit, "against", base, flush=True)
    code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {T!r}]\nos.chdir({T!r})\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', 'HEAD^1']\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], env={**os.environ, "PYTHONPATH": os.pathsep.join([CORE, T])}).returncode
    print("check-formulas", name, "rc", r, flush=True); bad |= r
sys.exit(1 if bad else 0)
