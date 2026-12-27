"""On a GitHub runner: the commit on top of main, with the repository's locked core, and the three commands of its own validation job."""
import os, pathlib, subprocess, sys, time

D, T = pathlib.Path(os.environ["COUNTDIR"]), "/w/check-tree"
MAIN, BASE = "9f5549229f935a41f765af9a9b60c86d54e94508", (D / "../base").read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", T, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", T], check=True)
for sha in (MAIN, BASE):
    for _ in range(3):
        if not subprocess.run(["git", "-C", T, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
git("checkout", "-q", BASE)
git("apply", "--index", str(D / "../change.patch"))
have, want = git("write-tree"), (D / "../tree.txt").read_text().split()[0]
print("the tree is the commit's:", have == want, flush=True)
if have != want:
    sys.exit("another tree")
git("checkout", "-q", "--detach", git("commit-tree", have, "-p", MAIN, "-m", "the change on main"))
env = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "PYTHONPATH")}
run = lambda *a: subprocess.run(a, cwd=T, env=env).returncode
bad = run("uv", "sync", "-q", "--locked", "--extra", "dev")
run("uv", "run", "--no-sync", "python", "-c", "import importlib.metadata as m; print('core', m.version('policyengine-core'))")
for name, command in (
    ("check-formulas", ("policyengine-core", "check-formulas", "--base-ref", MAIN)),
    ("rules guard", ("policyengine-core", "rules", "guard", "--base-ref", MAIN)),
    ("ruff format", ("ruff", "format", "--check", ".")),
):
    print("#####", name, flush=True)
    code = run("uv", "run", "--no-sync", *command)
    print(name, "rc", code, flush=True)
    bad |= code
sys.exit(1 if bad else 0)
