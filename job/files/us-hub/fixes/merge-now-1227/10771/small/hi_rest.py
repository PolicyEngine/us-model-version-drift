"""On a GitHub runner: the new commit joined with main; the YAML folders of tests.txt and the Python tests of py.txt."""
import concurrent.futures, importlib.metadata, json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
HERE = str(pathlib.Path(__file__).resolve().parent)
MAIN, OLD, NEW = "/w/main-tree", "/w/old-tree", "/w/new-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda t, *a: subprocess.run(["git", "-C", t, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", MAIN], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git(MAIN, "checkout", "-q", "FETCH_HEAD")
for tree, name in ((OLD, "old"), (NEW, "new")):
    git(MAIN, "worktree", "add", "-q", "--detach", tree, word("base"))
    git(tree, "apply", "--index", str(F / f"{name}.patch"))
    have = git(tree, "write-tree")
    print(name, "tree", have, "is main joined with the commit:", have == word(f"{name}.tree"), flush=True)
    if have != word(f"{name}.tree"):
        sys.exit("another tree")
    git(tree, "commit", "-q", "--no-verify", "-m", "the change")
version = next(line.split('"')[1] for line in (pathlib.Path(MAIN) / "pyproject.toml").read_text().splitlines() if line.startswith("version"))
print("ran at", word("head"), "after", word("first"), "against main", word("base"), "package", version, "core", next(d.version for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core"), flush=True)

T = pathlib.Path("/w/count")
T.mkdir(exist_ok=True)
bad, began = [], time.time()
line = lambda code, tree=NEW: [sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\n" + code]
def yaml(item):
    number, folders = item
    log = T / f"yaml-{number}.log"
    with open(log, "w") as out:
        rc = subprocess.run(line(f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({NEW!r}, p) for p in {folders!r}], {{'verbose': False}}))"""), stdout=out, stderr=subprocess.STDOUT).returncode
    text = log.read_text()
    print("##### YAML", *folders, "exit", rc, "after", round(time.time() - began), "s\n", text[-300 if not rc else -9000:], flush=True)
    return f"YAML {folders[0]}" if rc else None


lines = [x.split() for x in (F / "tests.txt").read_text().splitlines() if x.strip()]
bad += [f"missing {f}" for folders in lines for f in folders if not (pathlib.Path(NEW) / f).exists()]


def python(item):
    number, files = item
    log, own = T / f"py-{number}.log", T / f"tmp-{number}"
    own.mkdir()
    with open(log, "w") as out:
        rc = subprocess.run(line(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--durations=5', '--rootdir={NEW}', *{files!r}]))"), stdout=out, stderr=subprocess.STDOUT, env={**os.environ, "TMPDIR": str(own)}).returncode
    print("##### Python", len(files), "files and folders from", files[0], "exit", rc, "after", round(time.time() - began), "s\n", log.read_text()[-1500 if not rc else -9000:], flush=True)
    return f"Python tests from {files[0]}" if rc else None


py = (F / "py.txt").read_text().split()
bad += [f"missing {f}" for f in py if not (pathlib.Path(NEW) / f).exists()]
with concurrent.futures.ThreadPoolExecutor(2) as pool:  # Python in one line, YAML in the other
    first = pool.submit(lambda: [python(x) for x in ((0, py[:2]), (1, py[2:]))])
    second = pool.submit(lambda: [yaml(x) for x in enumerate(lines)])
    bad += [x for x in first.result() + second.result() if x]
print("SUMMARY: run complete |", "FAILED: " + ", ".join(bad) if bad else "all passed", flush=True)
sys.exit(1 if bad else 0)
