"""On a GitHub runner, for batch_check.py: like local_remote.py (base from GitHub, patch, proof of the tree), but the YAML cases run in chunks of about 300, each in a process of its own, two at a time; part.txt ("i K") says which share this machine takes: share 1 the Python tests, the others the YAML chunks. US + core hub."""
import concurrent.futures, os, pathlib, re, subprocess, sys, time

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
print("ran at", word("head"), flush=True)
names = [f for f in (F / "tests.txt").read_text().split() if (pathlib.Path(TREE) / f).exists()]
py = [f for f in names if f.endswith(".py")]
files = []
for f in names:
    p = pathlib.Path(TREE) / f
    if f.endswith(".py"):
        continue
    files += sorted(str(x.relative_to(TREE)) for x in p.rglob("*.yaml")) if p.is_dir() else [f]
files = list(dict.fromkeys(files))
cases = lambda f: len(re.findall(r"(?m)^\s*- (?:name|period|input|output|absolute_error_margin)\b", (pathlib.Path(TREE) / f).read_text(errors="replace"))) or 1
chunks, now, n, total = [], [], 0, 0
for f in files:
    k = cases(f); total += k
    if now and n + k > 300:
        chunks.append(now); now, n = [], 0
    now.append(f); n += k
if now:
    chunks.append(now)
print(len(files), "YAML files, about", total, "cases in", len(chunks), "chunks", flush=True)
HEAD = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n"
yaml_code = lambda c: HEAD + f"""import policyengine_us, policyengine_core
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, p) for p in {c!r}], {{'verbose': False}}))"""
py_code = lambda c: HEAD + f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir={TREE}', *{c!r}]))"
def job(j):
    kind, i, c = j
    t = time.time(); r = subprocess.run([sys.executable, "-I", "-B", "-c", (yaml_code if kind == "YAML" else py_code)(c)], capture_output=True, text=True)
    out = (r.stdout + r.stderr).replace(TREE + "/", "")
    last = next((x for x in reversed(out.split("\n")) if re.search(r"\d+ (passed|failed|error)", x)), out.strip()[-200:])
    print(f"##### {kind} chunk {i} rc {r.returncode}, {time.time() - t:.0f} s: {last}", flush=True)
    if r.returncode:
        bad = sorted(set(re.findall(r"(?m)^(?:FAILED|ERROR) ([^\s:]+)", out)))
        print(out[-6000:], flush=True)
        if not bad:
            print("\n".join(f"ERROR {f} (its process ended with {r.returncode})" for f in c[:1]), flush=True)
    return kind, r.returncode
FORMULA = [f for f in py if "test_check_formulas" in f]; REST = [f for f in py if f not in FORMULA]
if (pathlib.Path(TREE) / "policyengine_us/tests/code_health").exists():
    REST = [f for f in REST if "/code_health/" not in f]; HEALTH = ["policyengine_us/tests/code_health"]
jobs = [("Python", "formulas", FORMULA)] * bool(FORMULA) + [("Python", "rest", REST)] * bool(REST) + [("Python", "code health", HEALTH)] + [("YAML", i, c) for i, c in enumerate(chunks, 1)]
part = (F / "part.txt").read_text().split() if (F / "part.txt").exists() else None
if part:
    i, k = map(int, part)
    jobs = [j for j in jobs if (j[0] == "Python" if i == 1 else j[0] == "YAML" and j[1] % (k - 1) == i - 2)]
    print("part", i, "of", k, "|", len(jobs), "jobs", flush=True)
with concurrent.futures.ThreadPoolExecutor(2) as pool:
    done = list(pool.map(job, jobs))
y, p = any(r for k, r in done if k == "YAML"), any(r for k, r in done if k == "Python")
print("SUMMARY: YAML", "FAILED" if y else "passed", "| Python", "FAILED" if p else "passed")
sys.exit(1 if y or p else 0)
