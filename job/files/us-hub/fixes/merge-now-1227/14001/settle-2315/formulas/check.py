"""On a GitHub runner: apply each local commit's patch to its base and run core's static formula and usage checks against that base."""
import os, pathlib, subprocess, sys

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["CHECKDIR"])
bad = 0
for name in ("ks", "ne"):
    tree, base = f"/w/formulas-{name}", (F / f"{name}.base.txt").read_text().split()[0]
    git = lambda *a: subprocess.run(["git", "-C", tree, "-c", "user.name=t", "-c", "user.email=t@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", tree], check=True)
    git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base)
    git("checkout", "-q", "FETCH_HEAD"); git("apply", "--index", str(F / f"{name}.patch")); git("commit", "-q", "-m", "change")
    for check in ("check-formulas", "check-usage"):
        code = f"import sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nsys.argv = ['policyengine-core', {check!r}, '--base-ref', {base!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], cwd=tree, env={**os.environ, "PYTHONPATH": os.pathsep.join([CORE, tree])}, capture_output=True, text=True)
        print("#####", name, check, "exit", done.returncode, flush=True)
        print("\n".join((done.stdout + done.stderr).splitlines()[-40:]), flush=True)
        bad |= done.returncode
print("SUMMARY: formula checks", "FAILED" if bad else "passed")
sys.exit(1 if bad else 0)
