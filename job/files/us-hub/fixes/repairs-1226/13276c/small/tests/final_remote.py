"""On a GitHub runner: the commit's test folders, reform files (five cases a process) and Python files, two processes at a time with a memory guard."""
import concurrent.futures, os, pathlib, re, shutil, subprocess, sys, tempfile, threading, time

START = time.time()
CORE = next(p for p in sys.path if "/runtime/core-" in p)
D, T = pathlib.Path(os.environ["COUNTDIR"]), "/w/change-tree"
word = lambda n: (D / ".." / n).read_text().split()[0]


def tree(path, sha):
    subprocess.run(["git", "init", "-q", path], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", path, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", path, "checkout", "-q", "FETCH_HEAD"], check=True)


git = lambda *a: subprocess.run(["git", "-C", T, *a], check=True, capture_output=True, text=True).stdout.strip()
tree(T, word("base"))
git("apply", "--index", str(D / "../change.patch"))
have = git("write-tree")
print("commit", word("head"), "| the tree is the commit's:", have == word("tree.txt"), "| core", CORE.rsplit("-", 1)[1], flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
files = (D / "../tests.txt").read_text().split()
P = pathlib.Path("/w/pieces")
P.mkdir(exist_ok=True)
pieces, cases = [], 0
B = "policyengine_us/tests/policy/"
groups = {"education": "baseline/gov/ed", "broadband": "baseline/gov/fcc", "federal tax": "baseline/gov/irs", "states": "baseline/gov/states", "household": "baseline/household", "partners": "baseline/partners"}
for name, start in groups.items():
    pieces.append(("FOLDER " + name, "yaml", T, [f"{T}/{f}" for f in files if not f.endswith(".py") and f.startswith(B + start)]))
yaml = [f for f in files if re.search(r"policy/(contrib/(congress|harris)|reform)/", f)]
yaml += sorted(str(p.relative_to(T)) for p in (pathlib.Path(T) / "policyengine_us/tests/policy/contrib/cbo/itemized_deduction_value_cap").glob("*.yaml"))
for f in yaml:
    head, *rest = re.split(r"(?m)^(?=- name:)", (pathlib.Path(T) / f).read_text())
    cases += len(rest)
    for k in range(0, len(rest), 5):
        piece = P / f"{pathlib.Path(f).stem}_{k // 5 + 1}.yaml"
        piece.write_text(head + "".join(rest[k : k + 5]))
        pieces.append((piece.stem, "yaml", T, [str(piece)]))
python = [f for f in files if f.endswith(".py")]
health = [f for f in python if "/code_health/" in f]
for k in range(0, len(health), 12):
    pieces.append((f"code health {k // 12 + 1}", "py", T, health[k : k + 12]))
rest = [f for f in python if f not in health]
alone = [f for f in rest if re.search("reform_benefit_lists|household_spm_resource|mtr_measurement|uprating_series|deeming", f)]
pieces += [(pathlib.Path(f).stem, "py", T, [f]) for f in alone]
light = [f for f in rest if f not in alone]
for k in range(0, len(light), 5):
    pieces.append((f"python {k // 5 + 1}", "py", T, light[k : k + 5]))
if CORE.endswith("3.50.1"):
    changed = (D / "changed.txt").read_text().split()
    for name, sha in (("main", (D / "main.txt").read_text().split()[0]), ("the commit before", word("base"))):
        old = f"/w/old-{sha[:8]}"
        tree(old, sha)
        for f in changed:
            (pathlib.Path(old) / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(f"{T}/{f}", f"{old}/{f}")
        pieces.append((f"OLD: changed test files on {name}", "yaml", old, [f"{old}/{f}" for f in changed]))
taken = {f.removeprefix(T + "/") for p in pieces for f in p[3]} | set(yaml)
print("not in a piece:", [f for f in files if f not in taken and not f.endswith("itemized_deduction_value_cap")], flush=True)
print(len(pieces), "pieces,", cases, "reform cases,", len(python), "Python files", flush=True)
alone_now = threading.Lock()


def run(piece, limit):
    name, kind, where, names = piece
    start = f"import os, sys\nsys.path[:0] = [{CORE!r}, {where!r}]\nos.chdir({where!r})\n"
    if kind == "py":
        code = start + f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={where}', *{names!r}]))"
    else:
        code = start + f"""import policyengine_us
assert policyengine_us.__file__.startswith({where!r})
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), {names!r}, {{'verbose': False}}))"""
    t = time.time()
    with tempfile.TemporaryDirectory() as tmp, open(f"{tmp}/log", "w+") as log:
        env = {**os.environ, "TMPDIR": tmp}
        child = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdout=log, stderr=subprocess.STDOUT, env=env)
        peak, killed = 0, False
        while child.poll() is None:
            try:
                rss = int(re.search(r"VmRSS:\s+(\d+)", open(f"/proc/{child.pid}/status").read())[1]) / 1e6
            except (OSError, TypeError):
                rss = 0
            peak = max(peak, rss)
            if rss > limit:
                child.kill()
                killed = True
            time.sleep(0.5)
        log.seek(0)
        text = log.read()
    last = [l.strip("= ") for l in text.splitlines() if re.search(r"\d+ (passed|failed|error|skipped)", l)][-1:]
    return dict(name=name, kind=kind, code=child.returncode, killed=killed, seconds=round(time.time() - t), peak=round(peak, 1), last=last, text=text)


def show(r):
    print(f"{r['name']}: rc {r['code']}{' KILLED for memory' if r['killed'] else ''}, {r['seconds']} s, {r['peak']} GB, {r['last']}", flush=True)
    if r["code"] and not r["killed"]:
        lines = r["text"].splitlines()
        if r["name"].startswith("OLD"):
            lines = sorted({l for l in lines if l.startswith("FAILED")})
            print(len(lines), "FAILED lines")
        print("\n".join(l[:300] for l in lines[-60:]), flush=True)


results = []
pieces.sort(key=lambda p: p[1] == "py")
for kind, workers, limit in (("yaml", 2, 6.5), ("py", 3, 4.2)):
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        for r in pool.map(lambda p: run(p, limit), [p for p in pieces if p[1] == kind]):
            show(r)
            results.append(r)
for i, r in enumerate(results):
    if r["killed"]:
        results[i] = run(next(p for p in pieces if p[0] == r["name"]), 12.5)
        print("again, alone:", end=" ")
        show(results[i])
now = [r for r in results if not r["name"].startswith("OLD")]
count = lambda kind, what: sum(int((re.search(rf"(\d+) {what}", " ".join(r["last"])) or [0, 0])[1]) for r in now if r["kind"] == kind)
folders = sum(int((re.search(r"(\d+) passed", " ".join(r["last"])) or [0, 0])[1]) for r in now if r["name"].startswith("FOLDER"))
print("SUMMARY folder cases passed", folders, "| reform cases passed", count("yaml", "passed") - folders, "of", cases, "| Python passed", count("py", "passed"), "skipped", count("py", "skipped"), "failed", count("py", "failed"), "| pieces not ok:", [r["name"] for r in now if r["code"]])
bad = any(r["code"] for r in now)
extra = "count/remote.py" if CORE.endswith("3.50.1") else "tests/check_remote.py"
print("##########", extra, round(time.time() - START), "seconds so far", flush=True)
code = f"import sys, runpy\nsys.path[:0] = [{CORE!r}]\nrunpy.run_path({str(D / '..' / extra)!r}, run_name='__main__')"
bad |= subprocess.run([sys.executable, "-B", "-c", code], env={**os.environ, "COUNTDIR": str((D / ".." / extra).parent)}).returncode != 0
print("########## end", round(time.time() - START), "seconds", flush=True)
sys.exit(1 if bad else 0)
