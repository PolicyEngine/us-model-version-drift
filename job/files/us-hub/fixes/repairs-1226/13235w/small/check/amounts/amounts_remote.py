"""On a GitHub runner: 3,200 new made-up homes, main and the change, how far each is from the law in dollars."""
import collections, json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import draw  # noqa: E402

word = lambda n: (F / n).read_text().split()[0]
MAIN, NOW, YEARS = "/w/main-tree", "/w/now-tree", (2025, 2026, 2027, 2028)


def git(tree, *a):
    done = subprocess.run(["git", "-C", tree, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], capture_output=True, text=True)
    assert not done.returncode, done.stderr[-500:]
    return done.stdout.strip()


subprocess.run(["git", "init", "-q", MAIN], check=True)
for tried in range(4):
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


def law(home):
    """The reader's own reading of 26 U.S.C. 224, in cents."""
    if home["status"] == "SEPARATE":
        return 0
    tips = agi = 0
    for p in home["people"]:
        consulting, driving, wages = (round(100 * p[k]) for k in ("consulting", "driving", "wages"))
        net = (consulting + driving) * 9235 / 10000
        half = net * 153 / 2000 if net >= 40_000 else 0
        agi += wages + consulting + driving - half
        tips += sum(round(100 * amount) for amount, allowed in p["jobs"] if allowed)
        if driving > 0:
            share = half * driving / (driving + max(0, consulting))
            tips += min(round(100 * p["drive_tips"]), max(0, driving - share))
    limit = 30_000_000 if home["status"] == "JOINT" else 15_000_000
    steps = max(0, agi - limit) // 100_000
    return max(0, min(2_500_000, tips) - 10_000 * steps)


got = {}
for year in YEARS:
    for which, where in (("main", MAIN), ("now", NOW)):
        path = f"/w/tmp/{which}-{year}.json"
        done = subprocess.run([sys.executable, "-I", "-B", str(HERE / "calc.py"), where, CORE, which, str(year), path], capture_output=True, text=True)
        if done.returncode:
            sys.exit(done.stdout[-1500:] + done.stderr[-3000:])
        got[which, year] = json.load(open(path))

number, amount, losers, settled = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter), [], collections.Counter()
for year in YEARS:
    main, now = got["main", year], got["now", year]
    for i, home in enumerate(draw.homes(year, 800)):
        right = law(home) / 100
        settled["the two calculations of the law differ"] += abs(right - draw.law(home)) > .011
        a, b, s = main["open tip_income_deduction"][i], now["open tip_income_deduction"][i], now["settled tip_income_deduction"][i]
        ok = abs(s - right) < .011
        settled["right with every entry" if ok else "wrong with every entry"] += 1
        if not ok:
            print("settled but wrong", year, home, s, right)
        # With every entry the deduction is the lawful one, so that run's tax is the lawful tax.
        tax_law, tax_a, tax_b = now["settled income_tax"][i], main["open income_tax"][i], now["open income_tax"][i]
        da, db = abs(a - right), abs(b - right)
        word_ = ("right on both" if da < .011 and db < .011 else "right only now" if db < .011 else "right only on main" if da < .011
                 else "neither, nearer" if db < da - .011 else "neither, further" if db > da + .011 else "neither, same")
        kind = home["people"][0]["kind"] if len(home["people"]) == 1 or home["people"][1]["kind"] == "no tips" else "two workers"
        excluded = any(p["code"] in draw.LISTED and p["consulting"] > 0 and any(not good for _, good in p["jobs"]) for p in home["people"])
        for k in (kind, "ALL"):
            number[k][word_] += 1
            amount[k]["deduction off, main"] += da
            amount[k]["deduction off, now"] += db
            amount[k]["tax off, main"] += abs(tax_a - tax_law)
            amount[k]["tax off, now"] += abs(tax_b - tax_law)
        side = "nearer" if db < da - .011 else "further" if db > da + .011 else "same"
        amount["by side: " + side]["returns"] += 1
        amount["by side: " + side]["deduction moved towards or away"] += abs(da - db)
        amount["by side: " + side]["tax moved towards or away"] += abs(abs(tax_a - tax_law) - abs(tax_b - tax_law))
        if side == "further":
            why = "excluded employer on the list next to an own profit" if excluded else "another reason"
            amount["further: " + why]["returns"] += 1
            amount["further: " + why]["deduction"] += db - da
            losers.append((round(abs(tax_b - tax_law) - abs(tax_a - tax_law), 2), year, home["status"], kind, why,
                           [(p["code"], p["wages"], p["consulting"], p["driving"], p["jobs"]) for p in home["people"]], "main", round(a, 2), "now", round(b, 2), "law", round(right, 2)))
print("##### numbers")
for k, c in number.items():
    print(k, dict(sorted(c.items())))
print("##### amounts in dollars, added up")
for k, c in amount.items():
    print(k, {n: round(v, 2) for n, v in sorted(c.items())})
print("##### entries", dict(settled))
losers.sort(key=lambda x: -x[0])
print("##### further from the law:", len(losers), "- those with another reason, then the 15 largest")
for row in [x for x in losers if x[4] == "another reason"][:40]:
    print("  ", *row)
print("  ---")
for row in losers[:15]:
    print("  ", *row)
print("SUMMARY: done")
