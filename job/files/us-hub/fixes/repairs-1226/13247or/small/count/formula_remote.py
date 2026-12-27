"""On a GitHub runner: the shared rules of core, for main with the pull request before this commit and with this commit."""
import collections, json, os, pathlib, subprocess, sys, time

F = pathlib.Path(os.environ["PROBEDIR"])
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
CORE = next(p for p in sys.path if "/runtime/core-" in p)
word = lambda n: (F / n).read_text().split()[0]
W = pathlib.Path("/w/count-trees")
W.mkdir(exist_ok=True)


def git(where, *a, **more):
    return subprocess.run(["git", "-C", str(where), *a], check=True, capture_output=True, text=True, **more).stdout.strip()


subprocess.run(["git", "init", "-q", str(W / "main")], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", str(W / "main"), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("main")]).returncode:
        break
    time.sleep(20)
git(W / "main", "checkout", "-q", "FETCH_HEAD")
print("main", word("main"), flush=True)
for name in ("before", "now"):
    git(W / "main", "worktree", "add", "-q", "--detach", str(W / name), "HEAD")
    git(W / name, "apply", "--index", str(F / f"{name}.patch"))
    have = git(W / name, "write-tree")
    assert have == word(f"{name}.tree"), (name, have)
    git(W / name, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", name)
    print(name, "tree", have, "is right", flush=True)
for name in ("before", "now"):
    for command in (["check-formulas", "--base-ref", "HEAD^1"], ["rules", "guard", "--base-ref", "HEAD^1"]):
        print("#####", name, "against main:", *command, flush=True)
        r = subprocess.run([sys.executable, "-c", f"import sys\nsys.path[:0] = [{CORE!r}, {str(W / name)!r}]\nsys.argv = ['policyengine-core', *{command!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"], cwd=W / name, capture_output=True, text=True)
        print("rc", r.returncode, (r.stdout + r.stderr)[-6000:], flush=True)
print("DONE")
