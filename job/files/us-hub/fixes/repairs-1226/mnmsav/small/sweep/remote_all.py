"""On a GitHub runner: the formula check of core 3.54.0 against main, one other pull request's test case with and without this change, and the made-up households on main, before this step and now."""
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

print("##### the other pull request", flush=True)
try:
    sh("git", "fetch", "-q", "--depth", "1", URL, "refs/pull/13241/head:refs/other", cwd=repo)
    sh("git", "worktree", "add", "-q", "--detach", W / "other", "refs/other", cwd=repo)
    sh("git", "worktree", "add", "-q", "--detach", W / "both", "refs/other", cwd=repo)
    print("its head", sh("git", "rev-parse", "HEAD", cwd=W / "other")[1], flush=True)
    code = sh("git", "apply", "--index", "--reject", "--exclude=source_conflicts/*", "--exclude=changelog.d/*", HERE / "from_main.patch", cwd=W / "both", check=False, tail=8)[0]
    print("applied rc", code, flush=True)
    found = [p for p in (W / "other").rglob("*mn_mfip_housing_assistance_grant*") if ".git" not in p.parts]
    for p in found:
        text = p.read_text()
        print("=====", p.relative_to(W / "other"), flush=True)
        if p.suffix == ".py":
            print(text[:9000], flush=True)
        else:
            cases = text.split("\n- name:")
            for i, c in enumerate(cases):
                if "aregiver" in c.split("\n")[0] or i in (4, 5):
                    print(f"--- case at place {i}: - name:{c}"[:5000], flush=True)
    if not found:
        print("no such file; files that name housing in mfip:", [str(p.relative_to(W / "other")) for p in (W / "other/policyengine_us").rglob("*mfip*hous*")], flush=True)
    else:
        for where in ("other", "both"):
            print("run in", where, flush=True)
            sh(PY, HERE / "other_case.py", W / where, W / f"{where}.json", tail=25, check=False)
        a, b = (json.loads((W / f"{w}.json").read_text()) for w in ("other", "both"))
        for k in a:
            if a[k] != b.get(k):
                print("DIFFERS", k, a[k], "->", b.get(k), flush=True)
except SystemExit:
    print("the other pull request couldn't be compared", flush=True)

print("##### made-up households", flush=True)
for where in ("main", "before", "new"):
    print(where, "rc", sh(PY, "-I", HERE / "one_tree.py", W / where, W / f"{where}-homes.json", check=False, tail=12)[0], flush=True)
print("rc", sh(PY, "-I", HERE / "boxes.py", W / "main-homes.json", W / "before-homes.json", W / "new-homes.json", check=False, tail=700)[0], flush=True)
