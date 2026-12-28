"""On a GitHub runner: three versions of the model on the same made-up homes, then the formula check. Prints counts only."""
import os, pathlib, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
D = pathlib.Path(os.environ["COUNTDIR"])
word = lambda n: (D / n).read_text().split()[0]
US = "https://github.com/PolicyEngine/policyengine-us"


def tree(path, sha):
    git = lambda *a: subprocess.run(["git", "-C", path, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", path], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", path, "fetch", "-q", "--depth", "1", US, sha]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    return git


tree("/w/before-tree", word("before.txt"))
tree("/w/main-tree", word("base.txt"))
git = tree("/w/now-tree", word("base.txt"))
git("apply", "--index", str(D / "change.patch"))
have, want = git("write-tree"), word("tree.txt")
print("before", word("before.txt"), "| main", word("base.txt"), "| repair", word("head.txt"), "| the tree is the commit's:", have == want, "| core", CORE.rsplit("-", 1)[1], flush=True)
if have != want:
    sys.exit("another tree")
W = "/w/us-hub-count"
os.makedirs(W, exist_ok=True)
for path in D.glob("*.py"):
    shutil.copy(path, W)
bad = 0
for name, dates in (("before", "none"), ("main", "none"), ("now", "none"), ("now", "date")):
    t = time.time()
    done = subprocess.run([sys.executable, "-B", f"{W}/one.py", f"/w/{name}-tree", CORE, f"{W}/{name}-{dates}.json", dates], capture_output=True, text=True)
    print("#####", name, dates, "rc", done.returncode, round(time.time() - t), "seconds", done.stdout[-300:].replace("\n", "; "), flush=True)
    if done.returncode:
        print(done.stderr[-3000:], flush=True)
        bad = 1
if not bad:
    bad |= subprocess.run([sys.executable, "-B", f"{W}/compare.py", *(f"{W}/{n}.json" for n in ("before-none", "main-none", "now-none", "now-date"))]).returncode
git("commit", "-q", "-m", "the change")
t = "/w/now-tree"
lock = pathlib.Path(t, "uv.lock").read_text().split('name = "policyengine-core"\nversion = "')[1].split('"')[0]
core = "/w/tmp/formula-core"
subprocess.run(["uv", "pip", "install", "-q", "--python", sys.executable, "--no-deps", "--target", core, f"policyengine-core=={lock}"], check=True)
done = subprocess.run([sys.executable, "-I", "-B", "-c", f"""import os, sys
sys.path[:0] = [{core!r}, {t!r}]
os.chdir({t!r})
from importlib.metadata import distribution
sys.argv = ["policyengine-core", "check-formulas", "--base-ref", {word("base.txt")!r}]
sys.exit(next(e for e in distribution("policyengine-core").entry_points if e.name == "policyengine-core").load()())"""], capture_output=True, text=True)
print(f"FORMULAS core {lock} check-formulas --base-ref {word('base.txt')}: rc {done.returncode}\n" + (done.stdout + done.stderr)[-2500:], flush=True)
sys.exit(1 if bad or done.returncode else 0)
