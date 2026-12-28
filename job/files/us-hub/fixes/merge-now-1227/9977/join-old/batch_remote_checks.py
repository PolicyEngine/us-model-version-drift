"""On a GitHub runner, for batch_check.py: like local_remote.py (base from GitHub, patch, proof of the tree), but the YAML cases run in chunks of about 300, each in a process of its own, two at a time; part.txt ("i K") says which share this machine takes: share 1 the Python tests, the others the YAML chunks. US + core hub."""
import concurrent.futures, os, pathlib, re, subprocess, sys, tempfile, threading, time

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
RUNNING, OVER, LOCK = {}, set(), threading.Lock()   # process -> chunk; processes that were stopped for memory
def rss(pid):
    try:
        return int(re.search(r"VmRSS:\s+(\d+) kB", pathlib.Path(f"/proc/{pid}/status").read_text())[1]) / 1048576
    except (OSError, TypeError):
        return 0.0
def watch():   # the machine has 16 GB: before it runs out, the largest process stops and its chunk runs again later, in halves and alone
    while True:
        time.sleep(1)
        with LOCK:
            now = {q: rss(q.pid) for q in RUNNING}
            if len(now) > 1 and sum(now.values()) > 11.5 or sum(now.values()) > 13.8:
                q = max(now, key=now.get); OVER.add(q); q.kill()
def job(j):
    kind, i, c = j
    t = time.time(); out_file = tempfile.TemporaryFile("w+")
    q = subprocess.Popen([sys.executable, "-I", "-B", "-c", (yaml_code if kind == "YAML" else py_code)(c)], stdout=out_file, stderr=subprocess.STDOUT, text=True)
    with LOCK:
        RUNNING[q] = i
    top = 0.0
    while q.poll() is None:
        top = max(top, rss(q.pid)); time.sleep(1)
    with LOCK:
        RUNNING.pop(q); over = q in OVER
    out_file.seek(0); out = out_file.read().replace(TREE + "/", "")
    if over and len(c) > 1:
        print(f"##### {kind} chunk {i} stopped for memory at {top:.1f} GB after {time.time() - t:.0f} s: runs again in halves", flush=True)
        return kind, "AGAIN", j
    last = next((x for x in reversed(out.split("\n")) if re.search(r"\d+ (passed|failed|error)", x)), out.strip()[-200:])
    print(f"##### {kind} chunk {i} rc {q.returncode}, {time.time() - t:.0f} s, {top:.1f} GB: {last}", flush=True)
    if q.returncode:
        bad = sorted(set(re.findall(r"(?m)^(?:FAILED|ERROR) ([^\s:]+)", out)))
        print(out[-6000:], flush=True)
        if not bad:
            print("\n".join(f"ERROR {f} (its process ended with {q.returncode}{', memory' if over else ''})" for f in c[:1]), flush=True)
    return kind, q.returncode, j
FORMULA = [f for f in py if "test_check_formulas" in f]; REST = [f for f in py if f not in FORMULA]
if (pathlib.Path(TREE) / "policyengine_us/tests/code_health").exists():
    REST = [f for f in REST if "/code_health/" not in f]; HEALTH = ["policyengine_us/tests/code_health"]
jobs = [("Python", "formulas", FORMULA)] * bool(FORMULA) + [("Python", "rest", REST)] * bool(REST) + [("Python", "code health", HEALTH)] + [("YAML", i, c) for i, c in enumerate(chunks, 1)]
part = (F / "part.txt").read_text().split() if (F / "part.txt").exists() else None
if part:
    i, k = map(int, part)
    jobs = [j for j in jobs if (j[0] == "Python" if i == 1 else j[0] == "YAML" and j[1] % (k - 1) == i - 2)]
    print("part", i, "of", k, "|", len(jobs), "jobs", flush=True)
if (F / "only.txt").exists():   # the rest of a share whose machine was lost: these chunks only
    only = set((F / "only.txt").read_text().split()); jobs = [j for j in jobs if str(j[1]) in only]; print("only chunks", *sorted(only), "|", len(jobs), "jobs", flush=True)
threading.Thread(target=watch, daemon=True).start()
with concurrent.futures.ThreadPoolExecutor(2) as pool:
    done = list(pool.map(job, jobs))
while any(r == "AGAIN" for _, r, _ in done):
    parts = [(k, f"{i}.{h}", x) for k, r, (_, i, c) in done if r == "AGAIN" for h, x in ((1, c[: len(c) // 2]), (2, c[len(c) // 2 :]))]
    done = [d for d in done if d[1] != "AGAIN"] + [job(j) for j in parts]
y, p = any(r for k, r, _ in done if k == "YAML"), any(r for k, r, _ in done if k == "Python")
CHECK = HEAD + """from importlib.metadata import entry_points
main = next(iter(entry_points(group='console_scripts', name='policyengine-core'))).load()
sys.argv = ['policyengine-core', *ARGS]
sys.exit(main())"""
for cmd in (["check-formulas", "--base-ref", word("base")], ["rules", "guard", "--base-ref", word("base")]):   # the two checks of PR validation
    q = subprocess.run([sys.executable, "-I", "-B", "-c", CHECK.replace("*ARGS", "*" + repr(cmd))], capture_output=True, text=True)
    print("##### CHECK", *cmd, "rc", q.returncode, "|", (q.stdout + q.stderr)[-2500:], flush=True)
print("SUMMARY: YAML", "FAILED" if y else "passed", "| Python", "FAILED" if p else "passed")
sys.exit(1 if y or p else 0)
