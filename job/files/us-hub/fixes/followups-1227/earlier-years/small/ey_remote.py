"""On a GitHub runner: version 2.276.19, main and (if there is one) the repaired commit side by side: the four cases, then every changed variable asked by itself, then the tests."""
import collections, importlib.metadata, json, os, pathlib, re, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
HERE = str(pathlib.Path(__file__).resolve().parent)
BUDGET = os.environ.get("BUDGET", "1100")
MAIN, OLD, NEW = "/w/start-tree", "/w/old-tree", "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a, at=MAIN: subprocess.run(["git", "-C", at, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", MAIN], check=True)
for sha in (word("old"), word("base")):
    for tried in range(3):
        if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    if sha == word("old"):
        git("worktree", "add", "-q", "--detach", OLD, sha)
git("checkout", "-q", word("base"))
trees = {"old": OLD, "main": MAIN}
for name in ("start", "change") if word("head") != word("start") else ("start",):
    if name == "change":
        git("worktree", "add", "-q", "--detach", NEW, "HEAD")
        trees["now"] = NEW
    at = trees["main" if name == "start" else "now"]
    git("apply", "--index", str(F / f"{name}.patch"), at=at)
    have = git("write-tree", at=at)
    print("tree", have, f"is the {name} commit's tree:", have == word(f"{name}.tree"), flush=True)
    if have != word(f"{name}.tree"):
        sys.exit("another tree")
    git("commit", "-q", "--no-verify", "-m", name, at=at)
START = git("rev-parse", "HEAD")
print("old", word("old"), "main", word("start"), "on", word("base"), "head", word("head"), "core", next(d.version for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core"), flush=True)
T = pathlib.Path("/w/count")
T.mkdir(exist_ok=True)

changed = [f for f in git("diff", "--name-only", word("old"), START, "--", "policyengine_us/variables").splitlines() if f.endswith(".py")]
classes = lambda tree, f: re.findall(r"^class (\w+)\(Variable\)", (pathlib.Path(tree) / f).read_text(), re.M) if (pathlib.Path(tree) / f).exists() else []
SOME = ("CA", "NY", "TX")


def by_state(files, wide):
    names = collections.defaultdict(list)
    for f in files:
        bits = f.split("/")
        states = (bits[4].upper(),) if len(bits) > 5 and bits[2:4] in (["gov", "states"], ["gov", "local"]) else wide
        for name in classes(OLD, f):
            if name in classes(MAIN, f):
                for state in states:
                    names[state].append(name)
    return dict(names)


one = by_state(changed, SOME)
every = [str(p.relative_to(OLD)) for p in sorted((pathlib.Path(OLD) / "policyengine_us/variables").rglob("*.py")) if "/contrib/" not in str(p)]
others = by_state([f for f in every if f not in set(changed)], ("TX",))
stages = [{"title": "changed variables, homes A and B", "homes": ["A", "B"], "names": one}, {"title": "changed variables, home C", "homes": ["C"], "names": one}, {"title": "all other variables, home A", "homes": ["A"], "names": others}]
only = F / "only.txt"
if only.exists():  # a named list instead of the whole sweep: lines "variable STATE"
    named = collections.defaultdict(list)
    for line in only.read_text().splitlines():
        if line.strip():
            named[line.split()[1]].append(line.split()[0])
    stages = [{"title": "named variables", "homes": ["A", "B", "C"], "names": dict(named)}]
json.dump({"stages": stages}, open(T / "names.json", "w"))
print("changed files", len(changed), "| variables in both versions", len({n for v in one.values() for n in v}), "| other variables", len({n for v in others.values() for n in v}), flush=True)

YEARS = os.environ.get("YEARS", "2008,2009,2010,2007,2006,2005,1997,1985;2014,2013,2012,2011,2015,2016,2026").split(";")


def go(jobs):
    running = {}
    for name, tree, mode, years in jobs:
        log = open(T / f"{name}.log", "w")
        running[name] = subprocess.Popen([sys.executable, "-I", "-B", f"{HERE}/ey_calc.py", CORE, trees[tree], str(T / f"{name}.json"), mode, years, str(T / "names.json"), BUDGET], stdout=log, stderr=subprocess.STDOUT, cwd="/w")
    failed = [n for n, p in running.items() if p.wait()]
    for name in running:
        print("== log", name, (T / f"{name}.log").read_text()[-30000:].strip(), flush=True)
    return failed


bad = go([(f"cases-{t}", t, "cases", "0") for t in trees])
if not os.environ.get("NOSWEEP"):
    sweep = [(f"sweep-{t}-{i}", t, "sweep", y) for t in trees for i, y in enumerate(YEARS)]
    while sweep:
        bad += go(sweep[:4])
        sweep = sweep[4:]
    got = {t: {} for t in trees}
    for t in trees:
        for i in range(len(YEARS)):
            if (T / f"sweep-{t}-{i}.json").exists():
                got[t].update(json.load(open(T / f"sweep-{t}-{i}.json")))

    def compare(a, b):
        common = [k for k in got[a] if k in got[b]]
        stops, back, moved = collections.defaultdict(list), 0, collections.defaultdict(list)
        for k in common:
            x, y = got[a][k], got[b][k]
            if x[0] == "ok" and y[0] == "stop":
                name, state, home, period = k.split("|")
                stops[(name, y[1][:150], y[2], y[3])].append((state, home, period))
            elif x[0] == "stop" and y[0] == "ok":
                back += 1
            elif x[0] == y[0] == "ok" and x[1] != y[1]:
                moved[k.split("|")[0]].append((k, x[1], y[1]))
        answered = sum(got[a][k][0] == "ok" for k in common)
        print(f"##### {a} against {b}: asked in both {len(common)}, answered in {a} {answered}, stops in {b} only {sum(map(len, stops.values()))} in {len({s[0] for s in stops})} variables, stops in {a} only {back}, both answer with another value {sum(map(len, moved.values()))}", flush=True)
        for (name, error, last, first), where in sorted(stops.items(), key=lambda kv: (kv[0][1], kv[0][0])):
            states = sorted({w[0] for w in where})
            print(f"STOP {name} | {','.join(states)} | {''.join(sorted({w[1] for w in where}))} | {min(w[2] for w in where)}..{max(w[2] for w in where)} ({len(where)}) | {error} | read at {last} | from {first}")
        return moved

    compare("old", "main")
    if "now" in trees:
        compare("old", "now")
        moved = compare("main", "now")
        for name, rows in moved.items():
            print("MOVED", name, len(rows), rows[:4])
        same, other = 0, collections.defaultdict(list)
        for k, x in got["old"].items():
            y, z = got["main"].get(k), got["now"].get(k)
            if x[0] == "ok" and y and z and y[0] == "stop" and z[0] == "ok":
                if x[1] == z[1]:
                    same += 1
                else:
                    other[k.split("|")[0]].append((k, x[1], z[1]))
        print("##### answers given back:", same, "equal to the old version,", sum(map(len, other.values())), "another value")
        for name, rows in other.items():
            print("OTHER VALUE", name, len(rows), rows[:6])
        new = [k for k, z in got["now"].items() if z[0] == "ok" and got["main"].get(k, ["ok"])[0] == "stop" and got["old"].get(k, ["ok"])[0] == "stop"]
        print("##### answers in the repaired commit where both older versions stop:", len(new), sorted({k.split("|")[0] for k in new}))
bad and print("failed:", bad)

if "now" in trees and not os.environ.get("NOTESTS"):
    run = lambda code: subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {NEW!r}]\nos.chdir({NEW!r})\n" + code]).returncode
    entry = next(e for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core" for e in d.entry_points if e.name == "policyengine-core")
    module, name = entry.value.split(":")
    for words in (["check-formulas"], ["rules", "guard"]):
        argv = ["policyengine-core", *words, "--base-ref", word("base")]
        rc = run(f"sys.argv = {argv!r}\nfrom {module} import {name} as command\nsys.exit(command())")
        print("#####", " ".join(words), "against main", word("base"), "exit", rc, flush=True)
        if rc:
            bad.append(" ".join(words))
    files = (F / "tests.txt").read_text().split()
    missing = [f for f in files if not (pathlib.Path(NEW) / f).exists()]
    if missing:
        bad.append(f"missing {missing}")
    yaml = [f for f in files if "/policy/" in f]
    print("#####", len(yaml), "YAML folders", *yaml, flush=True)
    if run(f"from policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({NEW!r}, p) for p in {yaml!r}], {{'verbose': False}}))"):
        bad.append("YAML")
    py = [f for f in files if "/policy/" not in f]
    print("##### Python tests", *py, flush=True)
    if run(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '-W', 'ignore', '--rootdir={NEW}', *{py!r}]))"):
        bad.append("Python")
print("SUMMARY: run complete |", "FAILED: " + ", ".join(map(str, bad)) if bad else "all passed", flush=True)
sys.exit(1 if bad else 0)
