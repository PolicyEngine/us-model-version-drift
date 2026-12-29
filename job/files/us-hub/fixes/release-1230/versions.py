"""Checks out a version on the runner. A commit that only the hub's store has arrives as patches on a commit that GitHub has (prepare.py wrote them);
only the model's files travel, and all of them must have the commit's own hashes, so a run can't silently use something else."""
import hashlib, json, os, pathlib, subprocess, sys, time

WHERE = os.environ.get("VERSIONS", "")
LOCAL = json.loads(pathlib.Path(WHERE, "versions.json").read_text()) if WHERE else {}
GITHUB = "https://github.com/PolicyEngine/policyengine-us"


def git(where, *a, env=None):
    done = subprocess.run(["git", "-C", where, *a], capture_output=True, text=True, env={**os.environ, **(env or {})})
    if done.returncode:
        sys.exit(f"git {' '.join(a)[:200]}: {done.stderr[-800:]}")
    return done.stdout.strip()


def fetch(where, shas, depth=1):
    public = list(dict.fromkeys(LOCAL[s]["on"] if s in LOCAL else s for s in shas))
    for tried in range(4):
        if not subprocess.run(["git", "-C", where, "fetch", "-q", "--depth", str(depth), GITHUB, *public]).returncode:
            return
        time.sleep(20)
    sys.exit(f"GitHub doesn't give {public}")


def commit(where, sha):
    """The commit to check out: itself, or the one rebuilt from the patches."""
    if sha not in LOCAL:
        return sha
    v = LOCAL[sha]; env = {"GIT_INDEX_FILE": f"/w/index-{sha[:12]}"}
    git(where, "read-tree", v["on"], env=env)
    for name in v["patches"]:
        git(where, "apply", "--cached", "--binary", "--whitespace=nowarn", str(pathlib.Path(WHERE, name)), env=env)
    tree = git(where, "write-tree", env=env)
    lines = [l for l in git(where, "ls-tree", "-r", tree, "policyengine_us/").splitlines() if "\tpolicyengine_us/tests/" not in l]
    found = hashlib.sha256("\n".join(lines).encode()).hexdigest()
    if found != v["model"]:
        sys.exit(f"{sha} couldn't be rebuilt from its patches: its model files differ")
    print(f"{sha[:10]} rebuilt from {len(v['patches'])} patches on {v['on'][:10]}: all {len(lines)} model files are the commit's own", flush=True)
    return git(where, "-c", "user.name=run", "-c", "user.email=run@example.com", "commit-tree", tree, "-p", v["on"], "-m", sha)
