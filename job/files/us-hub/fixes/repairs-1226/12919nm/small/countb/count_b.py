"""On a GitHub runner: draw made-up New Mexico returns, run them on main, on the commit before the repair, on a trial variant and on the new commit, one version after the other,
compare all with the lawful amounts and print counts and at most 200 losers. Then run the test files on each version, and the gains file without each condition."""
import collections, json, os, pathlib, random, subprocess, sys, time

C = pathlib.Path(os.environ["COUNTDIR"]); sys.path.insert(0, str(C))
import checkdraw
import newdraw
from homes import RELATIVE, WORKER, draw, gains_deduction, household, member, tax

CORE = next(p for p in sys.path if "/runtime/core-" in p)
W = pathlib.Path("/w/tmp/countb"); W.mkdir(parents=True, exist_ok=True)
word = lambda n: (C / n).read_text().split()[0]
FILERS = "policyengine_us/variables/gov/states/nm/tax/income/_filers.py"
NM = "policyengine_us/tests/policy/baseline/gov/states/nm/tax/income"
FILES = ("deductions/nm_net_capital_gains_deduction.yaml", "deductions/nm_medical_care_expense_deduction.yaml", "credits/nm_ctc_qualifying_children.yaml", "deductions/certain_dependents/nm_deduction_for_certain_dependents.yaml")
say = lambda *a: print(*a, flush=True)
one = 'if x["status"]: t["filing_status"] = {y: x["status"]}'; assert WORKER.count(one) == 1
WORKER = WORKER.replace(one, 'st = x["status"][g] if isinstance(x["status"], list) else x["status"]\n            if st: t["filing_status"] = {y: st}')


def tree(name, sha, patch=None, want=None):
    t = W / name; git = lambda *a: subprocess.run(["git", "-C", str(t), *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", str(t)], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", str(t), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if patch:
        git("apply", "--index", str(C / patch)); have = git("write-tree"); assert have == word(want), "another tree"; say(name, "tree:", have)
    return t


def python(t, code, *args):
    start = f"import os, sys\nsys.path[:0] = [{CORE!r}, {str(t)!r}]\nos.chdir({str(t)!r})\n"
    return subprocess.run([sys.executable, "-I", "-B", "-c", start + code, *map(str, args)], capture_output=True, text=True)


public = word("c_public.txt")
trees = {"main": tree("main", word("c_main.txt")), "before": tree("before", public, "old.patch", "old_tree.txt"), "trial": tree("trial", public, "new.patch", "new_tree.txt"), "new": tree("new", public, "new.patch", "new_tree.txt")}
source = (trees["new"] / FILERS).read_text()
ENOUGH = """        couple
        & oldest
        & ~person("is_permanently_and_totally_disabled", period)
        & (income >= 2 * irs.income.exemption.amount)
"""
assert source.count(ENOUGH) == 1
# The trial counts the income of either spouse who is older than the others and not disabled, against one exemption amount.
(trees["trial"] / FILERS).write_text(source.replace(ENOUGH, """        couple
        & (age > tax_unit.project(tax_unit.max(where(couple, 0, age))))
        & ~person("is_permanently_and_totally_disabled", period)
        & (income >= irs.income.exemption.amount)
"""))

# 1. The households
J = lambda people, couples, agi, year=2024, law=None, **m: household("", year, people, couples, [law or (None, None)], "JOINT", [agi], **m)
fam = lambda f, o, y, oi=0, og=0, yg=0, w=75000, g=15000, **om: [member(f, w, g), member(o, oi, og, **om), member(y, 0, yg)]
apart = lambda gains, status: household("", 2024, [member(16, 72000), member(17, 0, gains), member(20, 30000)], [[1, 2]], [(0, None), (0, None)], [status, "SEPARATE"], [72000, 30000], [[0, 1], [2]])
calls = {label: household("", x["year"], x["people"], [x["couple"]] if x["couple"] else [], [x["law"]], x["status"], [x["agi"]]) for label, x in checkdraw.N.items()}
calls |= {
    "H1 filer 16 whose older spouse died, sibling 17 with 10,000 of gains, the sibling's spouse 40 (law 6,000 / 1,978.20)": J(fam(16, 40, 17, yg=10000), [[1, 2]], 90000),
    "H2 filer 16 with 150,000 of wages, sibling 17 with 100,000 of gains, the sibling's spouse 40 (law 0 / 5,238.20)": J(fam(16, 40, 17, yg=100000, w=150000, g=0), [[1, 2]], 150000),
    "H3 filer 16 whose spouse died, parent 40 who earns 9,000, the parent's spouse 17 (law 6,000 / 2,081.20)": J(fam(16, 40, 17, oi=9000), [[1, 2]], 90000),
    "H4 the same, the parent earns 10,099.99 (law 6,000 / 2,081.20)": J(fam(16, 40, 17, oi=10099.99), [[1, 2]], 90000),
    "H5 the same with 40,000 of wages and 35,000 of gains, the parent earns 9,000 (law 14,000 / 954.20)": J(fam(16, 40, 17, oi=9000, w=40000, g=35000), [[1, 2]], 75000),
    "H6 filer 18, disabled sibling 40 with 12,000 of gains, the sibling's spouse 17 (law 6,000 / 1,978.20)": J(fam(18, 40, 17, og=12000, is_permanently_and_totally_disabled=True), [[1, 2]], 90000),
    "P1 couple 40+17, child 16, the older earns 10,099.99, the younger 3,000 of gains (law 1,200)": J([member(40, 10099.99), member(17, 0, 3000), member(16)], [[0, 1]], 13099.99),
    "P2 the same with 10,100": J([member(40, 10100), member(17, 0, 3000), member(16)], [[0, 1]], 13100),
    "P3 the same with 10,100.01": J([member(40, 10100.01), member(17, 0, 3000), member(16)], [[0, 1]], 13100.01),
    "P4 2026, couple 38+17, child 15, the older earns 10,599.99, the younger 5,250 of gains (law 2,500)": J([member(38, 10599.99), member(17, 0, 5250), member(15)], [[0, 1]], 15849.99, 2026),
    "P5 the same with 10,600": J([member(38, 10600), member(17, 0, 5250), member(15)], [[0, 1]], 15850, 2026),
    "P6 2019, couple 38+17, child 15, the older earns 8,399.99, the younger 3,000 of gains (law 1,200)": J([member(38, 8399.99), member(17, 0, 3000), member(15)], [[0, 1]], 11399.99, 2019),
    "P7 the same with 8,400": J([member(38, 8400), member(17, 0, 3000), member(15)], [[0, 1]], 11400, 2019),
    "P8 couple 40+17, child 16, only the younger has income: 75,000 of wages, 15,000 of gains (law 6,000 / 2,174.20)": J([member(40), member(17, 75000, 15000), member(16)], [[0, 1]], 90000),
    "P9 the same with 80,000 of wages and 100,000 of gains (law 40,000 / 4,944.20)": J([member(40), member(17, 80000, 100000), member(16)], [[0, 1]], 180000),
    "P10 couple 40+17, baby 1, only the younger has income: 80,000 of wages, 100,000 of gains (law 40,000)": J([member(40), member(17, 80000, 100000), member(1)], [[0, 1]], 180000),
    "K1 filer 16 entered as the head, parent 40 who earns 20,000, the parent's spouse 17 with 4,000 of gains": J([member(16, 75000, 15000, is_tax_unit_head=True), member(40, 20000), member(17, 0, 4000)], [[1, 2]], 90000),
    "O1 two returns: a head of household of 16 with 72,000 of wages and a sibling of 17 with 9,000 of gains, whose spouse of 20 files separately (law 0, half of the gains are 4,500)": apart(9000, "HEAD_OF_HOUSEHOLD"),
    "O2 the same with 4,000 of gains": apart(4000, "HEAD_OF_HOUSEHOLD"),
    "O3 the same with 9,000 of gains, the filer is single": apart(9000, "SINGLE"),
    "O4 the same with 10,099 of gains, head of household": apart(10099, "HEAD_OF_HOUSEHOLD"),
}
sets = {"All 2,464 couples under 18 and their neighbours": draw()}
rng = random.Random(1327); pick = lambda lo, hi, step=100: rng.randrange(lo, hi, step); family = []
for i in range(112):  # the same draw as in the last count of this family
    year = (2023, 2024, 2025, 2026)[i % 4]; wages, own = pick(60000, 160000), rng.choice((0, pick(0, 40000))); theirs = rng.choice((0, 0, pick(0, RELATIVE[year]))); law = gains_deduction(year, own)
    a, b, age = rng.randint(30, 60), rng.randint(15, 17), rng.randint(15, 18); people = [member(age, wages, own), member(a), member(b, 0, theirs)]
    family.append(household("filer of 15 to 18 whose spouse died, married dependents of 30 to 60 and 15 to 17", year, people, [[1, 2]], [(law, tax(year, "JOINT", wages + own, law, 2))], "JOINT", [wages + own]))
    student = [member(rng.randint(19, 23), wages, own, is_full_time_student=True), member(rng.randint(35, 60)), member(b, 0, theirs)]
    family.append(household("the same, the filer is a student of 19 to 23", year, student, [[1, 2]], [(law, tax(year, "JOINT", wages + own, law, 2))], "JOINT", [wages + own]))
    two = rng.choice((0, pick(0, 20000))); full = gains_deduction(year, own + two); income = wages + own + two; child = lambda: member(rng.randint(15, 18), rng.choice((0, pick(100, 9000))))
    files = (full, tax(year, "JOINT", income, full, 1, 1))
    family.append(household("the couple of 30 to 60 and 15 to 17 files, child of 15 to 18", year, [member(a, wages, own), member(b, 0, two), child()], [[0, 1]], [files], "JOINT", [income]))
    small, less = pick(0, 2500), pick(0, 2500); full = gains_deduction(year, small)
    family.append(household("the same couple with little income", year, [member(a, less, 0), member(b, 0, small), child()], [[0, 1]], [(full, None)], "JOINT", [less + small]))
sets["All 448 of the fifth count"] = family
rng = random.Random(1327_2); more = []
for i in range(112):  # the same draw as in the last count of these kinds
    year = (2023, 2024, 2025, 2026)[i % 4]; wages, own = pick(60000, 160000), rng.choice((0, pick(0, 40000))); theirs = pick(RELATIVE[year], 40000); law = gains_deduction(year, own); a = rng.randint(35, 60)
    filer = member(18, wages, own) if i % 2 else member(rng.randint(19, 23), wages, own, is_full_time_student=True); owes = (law, tax(year, "JOINT", wages + own, law, 2, 1))
    more.append(household("filer of 18, or student of 19 to 23, whose spouse died, sibling of 17 with income and the sibling's spouse of 35 to 60", year, [filer, member(a), member(17, 0, theirs)], [[1, 2]], [owes], "JOINT", [wages + own]))
    more.append(household("filer of 15 to 17 whose spouse died, disabled sibling of 17 with income and the sibling's spouse of 35 to 60", year, [member(rng.randint(15, 17), wages, own), member(a), member(17, 0, theirs, is_permanently_and_totally_disabled=True)], [[1, 2]], [owes], "JOINT", [wages + own]))
    two = rng.choice((0, pick(0, 20000))); full = gains_deduction(year, own + two); income = wages + own + two; files = (full, tax(year, "JOINT", income, full, 1, 1)); child = member(rng.randint(17, 18), rng.choice((0, pick(100, 9000))))
    more.append(household("couple of 35 to 60 and 17 files, the older one works, child of 17 or 18", year, [member(a, wages, own), member(17, 0, two), child], [[0, 1]], [files], "JOINT", [income]))
    more.append(household("the same, only the spouse of 17 has income", year, [member(a), member(17, wages, own + two), child], [[0, 1]], [files], "JOINT", [income]))
    small, less = pick(0, 2500), pick(0, 2500)
    more.append(household("adult of 18 to 60 and spouse of 15 to 17 with little income, nobody else", year, [member(rng.randint(18, 60), less), member(rng.randint(15, 17), 0, small)], [[0, 1]], [(gains_deduction(year, small), None)], "JOINT", [less + small]))
sets["All 560 of the sixth count"] = more
sets["All 2,520 of the check"] = [household("check " + x["kind"], x["year"], x["people"], [x["couple"]] if x["couple"] else [], [x["law"]], x["status"], [x["agi"]]) for x in checkdraw.draw]
fresh = newdraw.drawn(); sets["All 1,000 new filers of 17 to 30"], sets["All 560 around the new condition"] = fresh[:1000], fresh[1000:]
assert [len(s) for s in sets.values()] == [2464, 448, 560, 2520, 1000, 560]
drawn = [x for s in sets.values() for x in s]; total = [name for name, s in sets.items() for _ in s]; groups = {}
for n, x in enumerate(drawn): groups.setdefault((x["year"], x["status"] is None, x["agi"] is None, "head_of_household_eligible" in x["more"]), []).append(n)
jobs = [*([x] for x in calls.values()), *([drawn[n] for n in g] for g in groups.values())]; (W / "jobs.json").write_text(json.dumps(jobs)); got = {}
for name, t in trees.items():
    began = time.time(); done = python(t, WORKER, W / "jobs.json", W / f"{name}.json"); assert done.returncode == 0, (name, done.stderr[-2500:])
    got[name] = json.loads((W / f"{name}.json").read_text()); say(name, "ran", round(time.time() - began), "s")
say("\nBY HAND: deduction / state tax after credits: law (if typed in) || main ; before ; trial ; new")
for n, (label, x) in enumerate(calls.items()): say(f"{label}: {x['law'][0][0]} / {x['law'][0][1]} || " + "  ;  ".join(" | ".join(f"{d:,.2f} / {t:,.2f}" for d, t in zip(*got[name][n])) for name in trees))
values = {name: {} for name in trees}
for name in trees:
    for g, (deduction, owed) in zip(groups.values(), got[name][len(calls):]):
        at = 0
        for n in g: size = len(drawn[n]["units"]); values[name][n] = (deduction[at : at + size], owed[at : at + size]); at += size

# 2. The count
tab, losers = collections.defaultdict(collections.Counter), []; others = ("before", "trial", "new")
for n, x in enumerate(drawn):
    for part, q in ((0, "D"), (1, "F")):
        step = lambda a, b: max(abs(i - j) for i, j in zip(values[a][n][part], values[b][n][part]))
        for kind in (x["kind"], total[n]):
            c = tab[kind]; c[q, "all"] += 1; c[q, "new-main"] += step("new", "main") > 0.02; c[q, "new-before"] += step("new", "before") > 0.02
        law = [v[part] for v in x["law"]]
        if None in law: continue
        far = {name: max(abs(a - b) for a, b in zip(values[name][n][part], law)) for name in trees}; ok = {name: far[name] < 0.02 for name in trees}
        for kind in (x["kind"], total[n]):
            c = tab[kind]; c[q, "n"] += 1; back = ok["before"] and not ok["main"] and not ok["new"]; c[q, "back"] += back; c[q, "back at main"] += back and step("new", "main") < 0.02
            c[q, "trial right, new not"] += ok["trial"] and not ok["new"]
            if back: c[q, "largest"] = max(c[q, "largest"], round(far["new"], 2))
            for name in others:
                c[q, name, ok["main"], ok[name]] += 1; away = far[name] - far["main"]; c[q, name, "further"] += away > 0.02; c[q, name, "closer"] += away < -0.02; c[q, name, "most"] = max(c[q, name, "most"], round(away, 2))
        if far["new"] > far["main"] + 0.02 or ok["main"] and not ok["new"]: losers.append((round(far["new"] - far["main"], 2), x["kind"], q, x["year"], json.dumps(x["people"]), x["agi"], x["status"], law, values["main"][n], values["new"][n]))
say("\nCOUNT, deduction (D) and state tax after credits (F). For each: households with a lawful amount; then for before, trial and new: right in both, only now, only on main, in neither; further than main (most); closer. Then: new apart from main, new apart from before; right only before, of those back at main's amount, largest distance; right in the trial and not now")
four = lambda c, q, name: " ".join(str(c[q, name, a, b]) for a, b in ((True, True), (False, True), (True, False), (False, False)))
for kind, c in tab.items():
    say(f"{kind} || " + " || ".join(f"{q} {c[q, 'n']} | " + " | ".join(f"{name} {four(c, q, name)}; {c[q, name, 'further']} ({c[q, name, 'most']}); {c[q, name, 'closer']}" for name in others) + f" | {c[q, 'new-main']}; {c[q, 'new-before']}; {c[q, 'back']}, {c[q, 'back at main']}; {c[q, 'largest']}; {c[q, 'trial right, new not']}" for q in "DF"))
losers.sort(key=lambda z: -z[0]); say(f"\nLOSERS on the new commit (further from the law than main, or right only on main): {len(losers)} by kind", dict(collections.Counter((x[1], x[2]) for x in losers)))
for x in losers[:100]: say(x)

# 3. The test files on each version, and the gains file without each condition
import yaml
load = lambda t, f: {c["name"]: c for c in yaml.safe_load((t / NM / f).read_text())}


def cases(t, path):
    done = python(t, f"""
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{str(path)!r}], {{'verbose': False}}))""")
    text = done.stdout + done.stderr
    return next((l.strip(" =") for l in reversed(text.splitlines()) if " passed" in l or " failed" in l), text[-1200:]), text


for f in FILES:
    old, mid, now = (load(trees[t], f) for t in ("main", "before", "new")); assert not set(old) - set(now) and not set(mid) - set(now) and all(now[n] == c for n, c in old.items()), f
    path = W / f.split("/")[-1]; path.write_text((trees["new"] / NM / f).read_text()); say(f"\nFILE {path.name}: cases on main {len(old)}, before {len(mid)}, new {len(now)}; none gone, main's unchanged; changed since the commit before: {[n for n, c in mid.items() if now[n] != c]}")
    for name in ("main", "before", "trial") if f == FILES[0] else ("main",):
        last, text = cases(trees[name], path); bad = [n for n in now if f"Test '{n}'" in text]; say(f"  the new file on {name}: {last} | failed: new since main {sum(n not in old for n in bad)}, older {sum(n in old for n in bad)}", bad if name != "main" else "")
chosen = [c for n, c in load(trees["new"], FILES[0]).items() if n not in load(trees["main"], FILES[0])]; (W / "since-main.yaml").write_text(yaml.safe_dump(chosen, sort_keys=False)); say("\nEach condition: the", len(chosen), "cases of the gains file that are new since main")
RULE = "two_filers = any_couple & joint & (head_entered | ~others_can_file)"; OTHERS = "others_can_file = ~only_couple | tax_unit.any(~couple & ~much_younger)"; INCOME = "others_can_file |= has_adult & tax_unit.any(~couple) & ~enough_income"
WITHOUT = {
    "without the joint status": (RULE, "two_filers = any_couple & (head_entered | ~others_can_file)"),
    "without the only couple": (OTHERS, "others_can_file = tax_unit.any(~couple & ~much_younger)"),
    "without the twelve years": (OTHERS, "others_can_file = ~only_couple"),
    "eleven years": ("YEARS_YOUNGER_THAN_SPOUSE = 12", "YEARS_YOUNGER_THAN_SPOUSE = 11"),
    "without the entered role": (RULE, "two_filers = any_couple & joint & ~others_can_file"),
    "without the income condition": (INCOME, "others_can_file |= False"),
    "the income condition also without other members": (INCOME, "others_can_file |= has_adult & ~enough_income"),
    "the income condition also without an adult": (INCOME, "others_can_file |= tax_unit.any(~couple) & ~enough_income"),
    "either spouse's income": (ENOUGH, ENOUGH.replace("        & oldest\n", "")),
    "also a disabled older spouse": (ENOUGH, ENOUGH.replace('        & ~person("is_permanently_and_totally_disabled", period)\n', "")),
    "once the exemption amount": (ENOUGH, ENOUGH.replace("2 * irs", "irs")),
}
for name, (old, new) in WITHOUT.items():
    assert source.count(old) == 1 and old != new, name
    (trees["new"] / FILERS).write_text(source.replace(old, new)); last, text = cases(trees["new"], W / "since-main.yaml"); say(f"\nCASES {name}: {last}"); [say("   failed:", n) for n in load(trees["new"], FILES[0]) if f"Test '{n}'" in text]
(trees["new"] / FILERS).write_text(source); say("COUNT DONE")
