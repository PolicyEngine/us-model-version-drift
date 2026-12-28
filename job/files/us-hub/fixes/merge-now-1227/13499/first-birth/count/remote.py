"""On a GitHub runner: main, the commit before the repair (both on GitHub) and the repair (its patch), the same homes on each, then the comparison."""
import concurrent.futures as cf, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, OUT = pathlib.Path(__file__).resolve().parent, "/tmp/count"
os.makedirs(OUT, exist_ok=True)
MAIN, BEFORE = "33d3dfc02327d71b28d7f9ede4ed2b181e4f5584", "5a2f6ca1be241c47e40a08b286addfe36a66b0e4"


def tree(sha, path):
    git = lambda *a: subprocess.run(["git", "-C", path, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", path], check=True)
    for tried in range(4):
        if not subprocess.run(["git", "-C", path, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    assert git("rev-parse", "HEAD") == sha
    return git


def calc(label):
    path = f"/tmp/{label}"
    code = f"import os, sys, runpy\nsys.path[:0] = [{CORE!r}, {path!r}]\nos.chdir({path!r})\nsys.argv = [{str(F / 'calc.py')!r}, {label!r}, {OUT!r}]\nrunpy.run_path(sys.argv[0], run_name='__main__')"
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True, timeout=3000)
    return r.returncode, "\n".join((r.stdout + r.stderr).splitlines()[-15:])


print("core", CORE.rsplit("-", 1)[-1], "| main", MAIN, "| before", BEFORE, "| now", (F / "head").read_text().strip(), flush=True)
tree(MAIN, "/tmp/main")
tree(BEFORE, "/tmp/before")
git = tree(BEFORE, "/tmp/now")
git("apply", "--index", str(F / "repair.patch"))
assert git("write-tree") == (F / "tree.txt").read_text().strip(), "another tree"
bad = 0
with cf.ThreadPoolExecutor(3) as pool:
    for code, said in pool.map(calc, ("main", "before", "now")):
        print(said, flush=True)
        bad |= code
if bad:
    sys.exit(1)
r = subprocess.run([sys.executable, "-I", "-B", str(F / "compare.py"), OUT], capture_output=True, text=True)
print(r.stdout[-90000:], r.stderr[-3000:], flush=True)
sys.exit(r.returncode)
