"""On a GitHub runner: the formula check of core 3.54.0 against main, and the made-up households on main, before this step and now."""
import json, os, pathlib, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
W = pathlib.Path("/tmp/x"); W.mkdir(exist_ok=True)
C = json.loads((HERE / "commits.json").read_text())
URL = "https://github.com/PolicyEngine/policyengine-us"
ENV = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "VIRTUAL_ENV", "PYTHONDONTWRITEBYTECODE")} | {"PYTHONDONTWRITEBYTECODE": "1", "GIT_AUTHOR_NAME": "run", "GIT_AUTHOR_EMAIL": "run@example.com", "GIT_COMMITTER_NAME": "run", "GIT_COMMITTER_EMAIL": "run@example.com"}


def sh(*a, cwd=W, check=True, tail=None):
    r = subprocess.run([str(x) for x in a], cwd=cwd, env=ENV, capture_output=True, text=True)
    text = (r.stdout + r.stderr).strip()
    if check and r.returncode:
        print("FAILED", a[:6], text[-3000:], flush=True); sys.exit(2)
    if tail:
        print("\n".join(text.splitlines()[-tail:]), flush=True)
    return r.returncode, r.stdout.strip()


repo = W / "repo"
sh("git", "init", "-q", repo)
for ref in (C["main"], C["live"]):
    sh("git", "fetch", "-q", "--depth", "1", URL, ref, cwd=repo)
sh("git", "worktree", "add", "-q", "--detach", W / "main", C["main"], cwd=repo)
sh("git", "worktree", "add", "-q", "--detach", W / "before", C["live"], cwd=repo)
sh("git", "worktree", "add", "-q", "--detach", W / "new", C["main"], cwd=repo)
sh("git", "apply", "--index", HERE / "from_main.patch", cwd=W / "new")
tree = sh("git", "write-tree", cwd=W / "new")[1]
print("tree is the commit's:", tree == C["tree"], C["head"], flush=True)
sh("git", "commit", "-q", "-m", "change", cwd=W / "new")
ENV["UV_PROJECT_ENVIRONMENT"] = str(W / "venv")
sh("uv", "sync", "-q", "--locked", "--extra", "dev", "--python", "3.13", cwd=W / "new")
PY, CORE = W / "venv/bin/python", W / "venv/bin/policyengine-core"
print("core", sh(PY, "-c", "import importlib.metadata as m; print(m.version('policyengine-core'))")[1], flush=True)
print("##### rules guard", flush=True)
print("rc", sh(CORE, "rules", "guard", "--base-ref", "HEAD^1", cwd=W / "new", check=False, tail=30)[0], flush=True)
print("##### check-formulas", flush=True)
print("rc", sh(CORE, "check-formulas", "--base-ref", "HEAD^1", cwd=W / "new", check=False, tail=60)[0], flush=True)
print("ruff rc", sh("uvx", "ruff@0.14.9", "format", "--check", "policyengine_us/variables/gov/states/mn", cwd=W / "new", check=False, tail=3)[0], flush=True)

print("##### made-up households", flush=True)
for where in ("main", "before", "new"):
    print(where, "rc", sh(PY, "-I", HERE / "one_tree.py", W / where, W / f"{where}-homes.json", check=False, tail=12)[0], flush=True)
print("rc", sh(PY, "-I", HERE / "boxes.py", W / "main-homes.json", W / "before-homes.json", W / "new-homes.json", check=False, tail=700)[0], flush=True)
