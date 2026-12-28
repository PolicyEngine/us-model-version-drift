"""On a GitHub runner: main, the earlier commit and the new commit, each joined with main, side by side on made-up homes; then the formula checks, the YAML folders of tests.txt (in processes of about 420 cases, two at a time) and the Python tests of py.txt."""
import concurrent.futures, functools, importlib.metadata, json, os, pathlib, re, subprocess, sys, threading, time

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
WAVES = [[("main", "plain"), ("old", "plain"), ("new", "plain")], [("main", "pairs"), ("old", "pairs"), ("new", "pairs")], [("new", "defaults"), ("new", "single")]]
bad, began = [], time.time()
for wave in WAVES:
    running = {}
    for tree, mode in wave:
        log = open(T / f"{tree}-{mode}.log", "w")
        running[f"{tree} {mode}"] = subprocess.Popen([sys.executable, "-I", "-B", f"{HERE}/ap_calc.py", CORE, {"main": MAIN, "old": OLD, "new": NEW}[tree], str(T / f"{tree}-{mode}.json"), tree, mode, HERE], stdout=log, stderr=subprocess.STDOUT, cwd="/w")
    bad += [f"count {n}" for n, p in running.items() if p.wait()]
    print("wave done after", round(time.time() - began), "s", flush=True)
for wave in WAVES:
    for tree, mode in wave:
        print("log", tree, mode, (T / f"{tree}-{mode}.log").read_text()[-500:].strip(), flush=True)
if not bad:
    sys.path.insert(0, HERE)
    import ap_compare, ap_homes  # noqa: E402, E401

    if ap_compare.show(ap_homes.all_homes(), {f"{t} {m}": json.loads((T / f"{t}-{m}.json").read_text()) for wave in WAVES for t, m in wave}):
        bad.append("the count: a wanted amount, an older status, another home, a default or a run alone")

line = lambda code, tree=NEW: [sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\n" + code]
print("##### formula and rules checks against main", flush=True)
entry = next(e for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core" for e in d.entry_points if e.name == "policyengine-core")
module, name = entry.value.split(":")
for words in (["check-formulas"], ["rules", "guard"]):
    argv = ["policyengine-core", *words, "--base-ref", word("base")]
    rc = subprocess.run(line(f"sys.argv = {argv!r}\nfrom {module} import {name} as command\nsys.exit(command())")).returncode
    print("#####", " ".join(argv), "exit", rc, flush=True)
    if rc:
        bad.append(" ".join(words))


RUNNING, OVER, LOCK = {}, set(), threading.Lock()


def rss(pid):
    try:
        return int(re.search(r"VmRSS:\s+(\d+) kB", pathlib.Path(f"/proc/{pid}/status").read_text())[1]) / 1048576
    except (OSError, TypeError):
        return 0.0


def watch():  # 16 GB machine: before it runs out, the largest process stops and its files run again later, in halves and alone
    while True:
        time.sleep(1)
        with LOCK:
            now = {q: rss(q.pid) for q in RUNNING}
            if len(now) > 1 and sum(now.values()) > 11.5:
                q = max(now, key=now.get)
                OVER.add(q)
                q.kill()


def yaml(item):
    number, files = item
    log, start = T / f"yaml-{number}.log", time.time()
    with open(log, "w") as out:
        q = subprocess.Popen(line(f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({NEW!r}, p) for p in {files!r}], {{'verbose': False}}))"""), stdout=out, stderr=subprocess.STDOUT)
        with LOCK:
            RUNNING[q] = number
        q.wait()
    with LOCK:
        RUNNING.pop(q)
        over = q in OVER
    if over and len(files) > 1:
        print(f"##### YAML {number} stopped for memory after {time.time() - start:.0f} s: again in halves", flush=True)
        return number, files, None, 0
    text = log.read_text()
    passed = re.findall(r"(\d+) passed", text)
    print(f"##### YAML {number}: {len(files)} files from {files[0][40:]}, {sum(map(cases, files))} cases, passed {passed[-1] if passed else 0}, exit {q.returncode}, {time.time() - start:.0f} s, at {time.time() - began:.0f} s", flush=True)
    if q.returncode:
        print(text[-7000:], flush=True)
    return number, files, q.returncode, int(passed[-1]) if passed else 0


cases = functools.cache(lambda f: len(re.findall(r"(?m)^- ", (pathlib.Path(NEW) / f).read_text(errors="replace"))))
folders = (F / "tests.txt").read_text().split()
bad += [f"missing {f}" for f in folders if not (pathlib.Path(NEW) / f).is_dir()]
files = list(dict.fromkeys(str(x.relative_to(NEW)) for f in folders for x in sorted((pathlib.Path(NEW) / f).rglob("*.y*ml"))))
chunks, now, n = [], [], 0
for f in files:
    if now and n + cases(f) > 420:
        chunks.append(now)
        now, n = [], 0
    now.append(f)
    n += cases(f)
chunks.append(now)
print("#####", len(folders), "YAML folders,", len(files), "files,", sum(map(cases, files)), "cases,", len(chunks), "processes, two at a time", flush=True)
threading.Thread(target=watch, daemon=True).start()
with concurrent.futures.ThreadPoolExecutor(2) as pool:
    done = list(pool.map(yaml, enumerate(chunks)))
while any(r[2] is None for r in done):
    halves = [(f"{r[0]}.{h}", part) for r in done if r[2] is None for h, part in ((1, r[1][: len(r[1]) // 2]), (2, r[1][len(r[1]) // 2 :]))]
    done = [r for r in done if r[2] is not None] + [yaml(x) for x in halves]
print("##### YAML total: passed", sum(r[3] for r in done), "of", sum(map(cases, files)), flush=True)
bad += [f"YAML {r[0]} from {r[1][0]}" for r in done if r[2]]
if sum(r[3] for r in done) != sum(map(cases, files)):
    bad.append("the number of YAML cases")
print("##### Python tests", flush=True)
py = (F / "py.txt").read_text().split()
if subprocess.run(line(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={NEW}', *{py!r}]))")).returncode:
    bad.append("Python tests")
print("SUMMARY: run complete |", "FAILED: " + ", ".join(bad) if bad else "all passed", flush=True)
sys.exit(1 if bad else 0)
