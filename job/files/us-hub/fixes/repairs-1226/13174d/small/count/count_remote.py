"""On a GitHub runner: main and the change, one after the other, on the same made-up households. Prints counts only."""
import os, pathlib, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
D = pathlib.Path(os.environ["COUNTDIR"])
MAIN, BASE = "9f5549229f935a41f765af9a9b60c86d54e94508", (D / "../base").read_text().split()[0]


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
git = tree("/w/now-tree", BASE)
git("apply", "--index", str(D / "../change.patch"))
have, want = git("write-tree"), (D / "../tree.txt").read_text().split()[0]
print("main", MAIN, "| now", (D / "../head").read_text().split()[0], "| the tree is the commit's:", have == want, flush=True)
if have != want:
    sys.exit("another tree")
os.makedirs("/w/us-hub-count", exist_ok=True)
for name in ("homes.py", "one.py", "compare.py", "rows.json"):
    shutil.copy(D / name, "/w/us-hub-count")
bad = 0
for name in ("main", "now"):
    t = time.time()
    print("#####", name, flush=True)
    bad |= subprocess.run([sys.executable, "-B", "/w/us-hub-count/one.py", f"/w/{name}-tree", CORE, f"/w/us-hub-count/{name}.json"]).returncode
    print(name, round(time.time() - t), "seconds", flush=True)
print("##### comparison", flush=True)
bad |= subprocess.run([sys.executable, "-B", "/w/us-hub-count/compare.py", "/w/us-hub-count/main.json", "/w/us-hub-count/now.json", "/w/us-hub-count/rows.json"]).returncode
sys.exit(1 if bad else 0)
