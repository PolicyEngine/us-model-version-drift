"""On a GitHub runner: fetch the base commit, apply the change, prove its tree, and run each line of both.txt and more.txt in a process of its own. With WITHBASE=1 it then runs both.txt without the change."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
lines = lambda n: [x.split() for x in (F / n).read_text().splitlines() if x.strip()]
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
git("apply", "--index", str(F / "change.patch"))
same = git("write-tree") == word("tree.txt")
print("core", CORE.rsplit("-", 1)[-1], "| the commit's tree:", same, word("head"), "| on", word("base"), flush=True)
if not same:
    sys.exit("another tree")
bad = []


def run(label, kind, paths):
    t = time.time()
    print(f"##### {label} {kind} {paths[0]}" + (f" and {len(paths) - 1} more" if len(paths) > 1 else ""), flush=True)
    if kind == "yaml":
        code = f"""import policyengine_us
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, p) for p in {paths!r}], {{'verbose': False}}))"""
    else:
        code = f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--durations=3', '--rootdir={TREE}', *{paths!r}]))"
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n" + code]).returncode
    print(f"RESULT {label} {paths[0]}: {'passed' if not r else f'FAILED ({r})'} in {time.time() - t:.0f} s", flush=True)
    if r:
        bad.append(f"{label} {paths[0]}")


for kind, *paths in lines("both.txt") + lines("more.txt"):
    run("NOW", kind, paths)
if os.environ.get("WITHBASE"):
    git("reset", "-q", "--hard", "FETCH_HEAD")
    print("the base commit's tree:", git("rev-parse", "FETCH_HEAD") == word("base") and not git("status", "--porcelain"), flush=True)
    for kind, *paths in lines("both.txt"):
        run("BASE", kind, paths)
print("SUMMARY", "all passed" if not bad else "FAILED: " + "; ".join(bad), flush=True)
sys.exit(1 if bad else 0)
