"""On a GitHub runner: a few named households on main and on a change, each in a run of its own."""
import json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


word = lambda n: (F / n).read_text().split()[0]
MAIN, NOW = "/w/main-tree", "/w/now-tree"
YEARS = [int(y) for y in os.environ.get("YEARS", "2025 2026 2027 2028").split()]


def git(tree, *a):
    done = subprocess.run(["git", "-C", tree, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], capture_output=True, text=True)
    assert not done.returncode, done.stderr[-500:]
    return done.stdout.strip()


subprocess.run(["git", "init", "-q", MAIN], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git(MAIN, "checkout", "-q", "FETCH_HEAD")
git(MAIN, "worktree", "add", "-q", "--detach", NOW, "HEAD")
git(NOW, "apply", "--index", str(F / "change.patch"))
tree = git(NOW, "write-tree")
print("tree", tree, "is the commit's tree:", tree == word("tree.txt"), "| commit", word("head"), "| main", word("base"), flush=True)
if tree != word("tree.txt"):
    sys.exit("another tree")
git(NOW, "commit", "-q", "--no-verify", "-m", "the change")
bad = 0

print("##### the description's households: main, then now", flush=True)
import named  # noqa: E402

sides = {}
for which, where in (("main", MAIN), ("now", NOW)):
    path = f"/w/tmp/named-{which}.json"
    done = subprocess.run([sys.executable, "-I", "-B", str(HERE / "named.py"), where, CORE, which, path], capture_output=True, text=True)
    if done.returncode:
        print(which, done.stdout[-1500:], done.stderr[-3000:])
    else:
        sides[which] = json.load(open(path))
if len(sides) == 2:
    for h in named.HOMES:
        print(h["label"], "|", sides["main"][h["label"]], "|", sides["now"][h["label"]])

print("SUMMARY: done", len(sides))
