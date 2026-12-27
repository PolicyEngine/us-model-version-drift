"""On a GitHub runner: the formula check on the change, then drawn homes with and without filled blanks, on main and with the change."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(__file__).resolve().parent
word = lambda n: (F / n).read_text().split()[0]
T = {"draw": ("/w/tree-draw", "a3f3034a03ce35c30c05124ace5453e912c75d6a"), "main": ("/w/tree-main", word("base")), "now": ("/w/tree-now", word("base"))}
def git(tree, *a):
    return subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
for tree, sha in T.values():
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    git(tree, "checkout", "-q", "FETCH_HEAD")
now = T["now"][0]
git(now, "apply", "--index", str(F / "change.patch"))
same = git(now, "write-tree") == word("tree.txt")
print("base", word("base"), "head", word("head"), "tree is the commit's tree:", same, "core", CORE.rsplit("-", 1)[-1], flush=True)
if not same:
    sys.exit("another tree")
git(now, "-c", "user.name=test", "-c", "user.email=test@example.org", "commit", "-q", "-m", "change")
def start(tree, code, **env):
    return subprocess.Popen([sys.executable, "-I", "-B", "-c", f"import os, sys, runpy\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\n" + code], env={**os.environ, "FORMULAS": "1", "RICH": "1", **env})
r = start(now, f"sys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {word('base')!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())").wait()
print("SUMMARY: formula check", "passed" if r == 0 else f"FAILED, code {r}", flush=True)
SHARDS = 2
def part(at, step, shard=0):
    tree = T[at][0]
    return start(tree, f"sys.argv = ['part.py', {tree!r}, {str(F)!r}, {step!r}, {at!r}, '{shard}', '{SHARDS}']\nrunpy.run_path({str(F / 'part.py')!r}, run_name='__main__')")
if part("draw", "draw").wait():
    sys.exit("draw failed")
codes = []
for at in ("main", "now"):  # two at a time, for the runner's memory
    codes += [j.wait() for j in [part(at, "calc", i) for i in range(SHARDS)]]
print("calc codes", codes, flush=True)
if any(codes):
    sys.exit("calc failed")
c = part("now", "tell").wait()
print("SUMMARY: count", "done" if c == 0 else f"FAILED, code {c}")
sys.exit(c or r)
