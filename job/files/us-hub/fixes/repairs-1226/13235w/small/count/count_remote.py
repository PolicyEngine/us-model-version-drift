"""On a GitHub runner: main and a change side by side on made-up homes, the changed test files on main, and the two formula checks."""
import collections, importlib.metadata, json, os, pathlib, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import draw  # noqa: E402

word = lambda n: (F / n).read_text().split()[0]
MAIN, NOW = "/w/main-tree", "/w/now-tree"
YEARS = [int(y) for y in os.environ.get("YEARS", "2025 2026 2027 2028").split()]


def git(tree, *a):
    done = subprocess.run(["git", "-C", tree, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], capture_output=True, text=True)
    assert not done.returncode, done.stderr[-500:]
    return done.stdout.strip()


subprocess.run(["git", "init", "-q", MAIN], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git(MAIN, "checkout", "-q", "FETCH_HEAD")
git(MAIN, "worktree", "add", "-q", "--detach", NOW, "HEAD")
git(NOW, "apply", "--index", str(F / "change.patch"))
tree = git(NOW, "write-tree")
print("tree", tree, "is the commit's tree:", tree == word("tree.txt"), "| commit", word("head"), "| main", word("base"), flush=True)
if tree != word("tree.txt"):
    sys.exit("another tree")
git(NOW, "commit", "-q", "--no-verify", "-m", "the change")
bad = 0

print("##### the two checks", flush=True)
found = next(d for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core")
module, name = next(e for e in found.entry_points if e.name == "policyengine-core").value.split(":")
for words in (["check-formulas"], ["rules", "guard"]):
    argv = ["policyengine-core", *words, "--base-ref", word("base")]
    code = f"import sys\nsys.path[:0] = {[p for p in sys.path if p]!r}\nsys.argv = {argv!r}\nfrom {module} import {name} as command\nsys.exit(command())"
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True, cwd=NOW, timeout=900)
    print(f"core {found.version}: {' '.join(argv)}: exit {done.returncode}\n{done.stdout[-4000:]}{done.stderr[-2000:]}", flush=True)
    bad |= bool(done.returncode)

print("##### this change's test files on main", flush=True)
names = [n for n in git(NOW, "diff", "--name-only", "HEAD^1", "HEAD").splitlines() if "/tests/" in n and n.endswith(".yaml")]
for n in names:
    shutil.copy(f"{NOW}/{n}", f"{MAIN}/{n}")
code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {MAIN!r}]
os.chdir({MAIN!r})
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({MAIN!r}, p) for p in {names!r}], {{'verbose': False}}))"""
done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
lines = [line for line in done.stdout.splitlines() if line.startswith("FAILED") or " passed" in line or " failed" in line]
print("\n".join(line[:230] for line in lines[-70:]), flush=True)
git(MAIN, "checkout", "-q", "--", ".")

print("##### the description's households: main, then now", flush=True)
import named  # noqa: E402

sides = {}
for which, where in (("main", MAIN), ("now", NOW)):
    path = f"/w/tmp/named-{which}.json"
    done = subprocess.run([sys.executable, "-I", "-B", str(HERE / "named.py"), where, CORE, which, path], capture_output=True, text=True)
    if done.returncode:
        print(which, done.stdout[-1500:], done.stderr[-3000:])
    else:
        sides[which] = json.load(open(path))
if len(sides) == 2:
    for h in named.HOMES:
        print(h["label"], "|", sides["main"][h["label"]], "|", sides["now"][h["label"]])

print("##### made-up homes", flush=True)
got = {}
for year in YEARS:
    for which, where in (("main", MAIN), ("now", NOW)):
        path = f"/w/tmp/{which}-{year}.json"
        done = subprocess.run([sys.executable, "-I", "-B", str(HERE / "calc.py"), where, CORE, which, str(year), path], capture_output=True, text=True)
        if done.returncode:
            sys.exit(done.stdout[-1500:] + done.stderr[-3000:])
        got[which, year] = json.load(open(path))
same = lambda a, b: abs(a - b) < .011
kinds, codes, unknown = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter), collections.Counter()
losers, taxes, settled = [], [], collections.Counter()
for year in YEARS:
    homes = draw.homes(year, 800)
    main, now = got["main", year], got["now", year]
    for i, home in enumerate(homes):
        right, a, b = draw.law(home), main["open tip_income_deduction"][i], now["open tip_income_deduction"][i]
        word_ = ("right on both" if same(a, right) and same(b, right) else "right only now" if same(b, right) else "right only on main" if same(a, right)
                 else "wrong on both, nearer" if abs(b - right) < abs(a - right) - .011 else "wrong on both, further" if abs(b - right) > abs(a - right) + .011 else "wrong on both, same")
        kind = home["people"][0]["kind"] if len(home["people"]) == 1 or home["people"][1]["kind"] == "no tips" else "two workers"
        kinds[kind][word_] += 1
        kinds["all"][word_] += 1
        if not same(a, b):
            kinds[kind]["moved"] += 1
            kinds["all"]["moved"] += 1
        if kind == "job and consulting":
            p = home["people"][0]
            codes[p["code"]][word_] += 1
            if p["code"] in draw.LISTED and p["consulting"] > 0:
                unknown["employer eligible" if p["jobs"][0][1] else "employer excluded"] += 1
        if word_ in ("right only on main", "wrong on both, further"):
            losers.append((year, home["status"], kind, [(p["code"], p["wages"], p["consulting"], p["driving"], p["jobs"]) for p in home["people"]], "main", a, "now", b, "law", round(right, 2)))
        taxes.append((now["open income_tax"][i] - main["open income_tax"][i], year, i))
        s = now["settled tip_income_deduction"][i]
        settled["right" if same(s, right) else "wrong"] += 1
        if not same(s, right):
            print("settled but wrong", year, home["status"], home["people"], s, right)
print("homes", len(taxes))
for kind, c in kinds.items():
    print(kind, dict(sorted(c.items())))
print("one worker, one job, own consulting profit, code on the list:", dict(unknown))
print("job and consulting by code (only those that moved or lost):")
for code in sorted(codes):
    print("  ", code, "on the list" if code in draw.LISTED else "left out", dict(sorted(codes[code].items())))
print("with every entry that settles it:", dict(settled))
print("federal tax, now less main: lowest", [round(x[0], 2) for x in sorted(taxes)[:5]], "highest", [round(x[0], 2) for x in sorted(taxes)[-5:]])
print("losers", len(losers))
for row in losers[:200]:
    print("  ", *row)
print("##### the largest amounts for one return with $25,000 of job tips and code 102")
for year in YEARS:
    plan, main, now = draw.sweep(year), got["main", year], got["now", year]
    rows = [(round(main["sweep income_tax"][i] - now["sweep income_tax"][i], 2), home["at"], main["sweep income_tax"][i], now["sweep income_tax"][i], now["sweep tip_income_deduction"][i])
            for i, home in enumerate(plan)]
    for label, chosen in (("all", rows), ("without gains", [x for x in rows if not x[1][3]]), ("consulting profit of $100", [x for x in rows if x[1][2] == 100]),
                          ("the two named ones", [x for x in rows if x[1] in (("SINGLE", 64_020, 100, 25_000), ("SINGLE", 25_000, 219_000, 0))])):
        for row in sorted(chosen, reverse=True)[:3]:
            print(year, label, "saves", *row)
    print(year, "smallest saving", min(rows)[:2])
print("SUMMARY: checks", "FAILED" if bad else "passed", "| settled wrong", settled["wrong"])
sys.exit(1 if bad else 0)
