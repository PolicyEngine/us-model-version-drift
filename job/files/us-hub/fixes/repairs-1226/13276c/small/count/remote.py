"""On a GitHub runner: main and the change, one after the other, on the same made-up households. Prints counts only."""
import os, pathlib, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
D = pathlib.Path(os.environ["COUNTDIR"])
word = lambda n: (D / ".." / n).read_text().split()[0]
MAIN, RELEASE = (D / "main.txt").read_text().split()[:2]


def tree(path, sha):
    git = lambda *a: subprocess.run(["git", "-C", path, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", path], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", path, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    return git


tree("/w/main-tree", MAIN)
git = tree("/w/now-tree", word("base"))
git("apply", "--index", str(D / "../change.patch"))
have, want = git("write-tree"), word("tree.txt")
print("main", MAIN, "| now", word("head"), "| the tree is the commit's:", have == want, "| core", CORE.rsplit("-", 1)[1], flush=True)
if have != want:
    sys.exit("another tree")
W = "/w/us-hub-count"
os.makedirs(W, exist_ok=True)
for path in [*D.glob("*.py"), *D.glob("*.json")]:
    shutil.copy(path, W)
tree("/w/release-tree", RELEASE)
print("release", RELEASE, flush=True)
zone = subprocess.Popen([sys.executable, "-B", f"{W}/zone.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
bad = 0
for name, which in (("main", "main"), ("now", "new"), ("release", "release")):
    t = time.time()
    done = subprocess.run([sys.executable, "-B", f"{W}/one.py", f"/w/{name}-tree", CORE, f"{W}/result-{name}", which], capture_output=True, text=True)
    print("#####", name, "rc", done.returncode, round(time.time() - t), "seconds", flush=True)
    if done.returncode:
        print(done.stdout[-1500:], done.stderr[-4000:], flush=True)
        bad = 1
if not bad:
    print("##### comparison", flush=True)
    bad |= subprocess.run([sys.executable, "-B", f"{W}/compare.py", f"{W}/result-main", f"{W}/result-now", f"{W}/result-release"]).returncode
print("##### near the lowest award, arithmetic", flush=True)
print(zone.communicate(timeout=1500)[0], flush=True)
sys.exit(1 if bad or zone.returncode else 0)
