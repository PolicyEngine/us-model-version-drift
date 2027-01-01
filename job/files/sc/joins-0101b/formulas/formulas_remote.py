"""On a GitHub runner: core's check-formulas for three joined commits (as patches on one main commit)."""
import os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
base = (F / "base").read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, "-c", "user.name=check", "-c", "user.email=check@example.invalid", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode:
        break
    time.sleep(20)
for n in ("maryland", "custody", "montana"):
    git("checkout", "-q", "-f", base); git("apply", "--index", str(F / f"{n}.patch")); git("commit", "-q", "-m", n)
    print("#####", n, git("write-tree"), flush=True)
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {base!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"], capture_output=True, text=True)
    print((r.stdout + r.stderr)[-3500:], "\nFORMULA CHECK", n, "rc", r.returncode, flush=True)
