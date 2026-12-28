"""On a GitHub runner: fetch a base commit, apply a local commit's patch, prove the tree, then run groups of tests side by side, then core's formula check and rules guard against the base commit."""
import os, pathlib, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
print("ran at head", word("head"), flush=True)
git("-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "change")
start = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n"
bad = []

def group(item):
    number, line = item
    names = line.split()
    if ".yaml" in names[0]:
        code = f"""import policyengine_us
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, p) if not p.startswith('VALUES/') else os.path.join({str(F / 'values')!r}, p[7:]) for p in {names!r}], {{'verbose': False}}))"""
    else:
        code = f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={TREE}', *{names!r}]))"
    log, began = pathlib.Path(f"/tmp/group-{number}.log"), time.time()
    tmp = pathlib.Path(f"/tmp/group-{number}"); tmp.mkdir()
    with open(log, "w") as out:
        try:
            rc = subprocess.run([sys.executable, "-I", "-B", "-c", start + code], stdout=out, stderr=subprocess.STDOUT, timeout=5400, env={**os.environ, "TMPDIR": str(tmp)}).returncode
        except subprocess.TimeoutExpired:
            rc = "timeout"
    text = log.read_text(errors="replace").splitlines()
    keep = [l[:330] for l in text if re.search(r"^FAILED|^ERROR|AssertionError|^E  | differs | is not |\b\d+ (passed|failed)", l)]
    print(f"##### group {number} rc {rc} {time.time() - began:.0f} s, {len(names)} paths, first {names[0]}")
    print("\n".join(keep[:160]), flush=True)
    if rc:
        print("\n".join(l[:200] for l in text[-6:]), flush=True)
        bad.append(f"group{number}")

def check(command):
    code = start + f"""from importlib.metadata import distributions
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', *{command!r}, '--base-ref', {word('base')!r}]
sys.exit(entry.load()())"""
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    print("#####", " ".join(command), "rc", r.returncode, "\n" + (r.stdout + r.stderr)[-3500:], flush=True)
    if r.returncode:
        bad.append(command[0])

check(["check-formulas"]); check(["rules", "guard"])
lines = [l for l in (F / "groups.txt").read_text().splitlines() if l.strip()]
with ThreadPoolExecutor(2) as pool:
    list(pool.map(group, enumerate(lines, 1)))
print("SUMMARY:", "FAILED " + " ".join(bad) if bad else "all groups and both checks passed")
sys.exit(1 if bad else 0)
