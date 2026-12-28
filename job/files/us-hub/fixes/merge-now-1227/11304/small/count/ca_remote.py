"""On a GitHub runner: main, aba8f7cd36 and the new commit side by side on made-up homes; then the formula checks."""
import importlib.metadata, json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"]); HERE = str(pathlib.Path(__file__).resolve().parent)
TREES = {"main": "/w/main-tree", "old": "/w/old-tree", "new": "/w/new-tree"}
MAIN = TREES["main"]
word = lambda n: (F / n).read_text().split()[0]
git = lambda t, *a: subprocess.run(["git", "-C", t, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", MAIN], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git(MAIN, "checkout", "-q", "FETCH_HEAD")
for n in ("old", "new"):
    git(MAIN, "worktree", "add", "-q", "--detach", TREES[n], word("base"))
    git(TREES[n], "apply", "--index", str(F / f"{n}.patch"))
    have = git(TREES[n], "write-tree")
    print(n, "tree", have, "is the commit's tree:", have == word(f"{n}.tree"), flush=True)
    if have != word(f"{n}.tree"):
        sys.exit("another tree")
    git(TREES[n], "commit", "-q", "--no-verify", "-m", "the change")
print("ran at", word("head"), "against main", word("base"), "core", next(d.version for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core"), flush=True)
T = pathlib.Path("/w/count"); T.mkdir(exist_ok=True)
NEWEST = TREES["new"]
B = "policyengine_us/tests/policy/baseline/"
listed = (F / "tests.txt").read_text().split()
missing = [f for f in listed if not (pathlib.Path(NEWEST) / f).exists()]
YAML = [f for f in listed if not f.endswith(".py")]
GROUPS = {"aca": [f for f in YAML if "/aca" in f or "/hbex" in f], "medicaid": [f for f in YAML if "/medicaid" in f], "household": [f for f in YAML if f.endswith("/household")]}
GROUPS["partners and taxes"] = [f for f in YAML if ("/partners/" in f or "/irs/" in f or "/contrib/" in f) and not any(f in g for g in GROUPS.values())]
GROUPS["states and the rest"] = [f for f in YAML if not any(f in g for g in GROUPS.values())]
HEALTH = [f for f in listed if "/code_health/" in f]
PY = {"python": [f for f in listed if f.endswith(".py") and f not in HEALTH], "code health": HEALTH}
CASES = B + "gov/aca/ptc/california_monthly_credit.yaml"
(pathlib.Path(TREES["old"]) / CASES).write_text((pathlib.Path(NEWEST) / CASES).read_text())


def command(t, m):
    here = TREES[t]
    lead = f"import os, sys\nsys.path[:0] = [{CORE!r}, {here!r}]\nos.chdir({here!r})\n"
    if m.startswith("yaml "):
        files = [CASES] if m == "yaml new cases" else GROUPS[m[5:]]
        return lead + f"from policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({here!r}, p) for p in {files!r}], {{'verbose': False}}))"
    return lead + f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={here}', *{PY[m[3:]]!r}]))"


TESTS = [("new", "yaml " + g) for g in GROUPS] + [("new", "py python"), ("new", "py code health"), ("main", "py code health"), ("old", "yaml new cases")]
print({g: len(f) for g, f in {**GROUPS, **PY}.items()}, "missing", missing, flush=True)
COUNT = [(t, m) for m in ("plain", "pairs", "national-2027", "national-2028", "national-2026") for t in TREES] + [("new", f"california-{y}") for y in (2026, 2027, 2028)]
bad, began, runs, tested = [f"missing {missing}"] if missing else [], time.time(), {}, {}


def rss(p):
    try:
        return int(pathlib.Path(f"/proc/{p.pid}/statm").read_text().split()[1]) * 4096 / 1e9 if p.poll() is None else 0.0
    except (OSError, IndexError):  # it ended just now
        return 0.0



def start(t, m):
    env = {**os.environ, "TMPDIR": str(T / f"tmp-{t}-{m}".replace(" ", "-"))}
    pathlib.Path(env["TMPDIR"]).mkdir(exist_ok=True)
    args = ["-c", command(t, m)] if m.startswith(("yaml ", "py ")) else [f"{HERE}/ca_calc.py", CORE, TREES[t], str(T / f"{t}-{m}.json"), m, HERE]
    return subprocess.Popen([sys.executable, "-I", "-B", *args], stdout=open(T / f"{t}-{m}.log", "w"), stderr=subprocess.STDOUT, cwd="/w", env=env)


def work(jobs, most, begin_below):
    running, said = {}, time.time()
    while jobs or running:
        size = sum(rss(p) for p in running.values())
        if jobs and len(running) < most and (not running or size < begin_below):
            key = jobs.pop(0); running[key] = start(*key); time.sleep(15 if begin_below < 9 else 1); continue
        if size > 11.5 and len(running) > 1:  # one of this script's own children goes back into the queue
            key = list(running)[-1]; p = running.pop(key); p.kill(); p.wait(); jobs.append(key); most = 1
            print("memory", round(size, 1), "GB: again later, alone:", *key, flush=True); continue
        for key, p in list(running.items()):
            if p.poll() is not None:
                t, m = key; del running[key]
                print(round(time.time() - began), "s", t, m, "exit", p.returncode, (T / f"{t}-{m}.log").read_text().strip().split("\n")[-1][-260:], flush=True)
                yield t, m, p.returncode
        if time.time() - said > 120:
            said = time.time(); print("  ", round(said - began), "s, running", {" ".join(k): round(rss(p), 1) for k, p in running.items()}, flush=True)
        time.sleep(1)


for t, m, rc in work(COUNT, 4, 9.5):
    if rc:
        bad.append(f"count {t} {m}"); print((T / f"{t}-{m}.log").read_text()[-1500:])
    else:
        runs[f"{t} {m}"] = json.loads((T / f"{t}-{m}.json").read_text())
if not any(b.startswith("count") for b in bad):
    sys.path.insert(0, HERE)
    import ca_compare, ca_homes  # noqa: E402, E401
    if ca_compare.show(ca_homes.HOMES, runs, ca_homes.national):
        bad.append("another household or state changes a result, or something stops")
print("##### formula checks against main", flush=True)
entry = next(e for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core" for e in d.entry_points if e.name == "policyengine-core")
module, name = entry.value.split(":")
for words in (["check-formulas"], ["rules", "guard"]):
    argv = ["policyengine-core", *words, "--base-ref", word("base")]
    rc = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREES['new']!r}]\nos.chdir({TREES['new']!r})\nsys.argv = {argv!r}\nfrom {module} import {name} as command\nsys.exit(command())"]).returncode
    print("#####", " ".join(argv), "exit", rc, flush=True)
    if rc:
        bad.append(" ".join(words))
print("##### tests", flush=True)
for t, m, rc in work(TESTS, 3, 5.0):
    text = (T / f"{t}-{m}.log").read_text()
    print("#####", t, m, "exit", rc, "|", [l for l in text.split("\n") if " passed" in l or " failed" in l][-1:], flush=True)
    if rc:
        if t == "new":
            bad.append(f"tests {m}")
        keep = [l for l in text.split("\n") if l.startswith(("  Test '", "    ", "E  ", "FAILED", "ERROR")) and "site-packages" not in l]
        print("\n".join(l[:330] for l in (keep if t == "new" else [l for l in keep if l.startswith(("  Test '", "FAILED"))])[:120]), flush=True)
print("SUMMARY: run complete |", "FAILED: " + ", ".join(bad) if bad else "all passed", flush=True)
sys.exit(1 if bad else 0)
