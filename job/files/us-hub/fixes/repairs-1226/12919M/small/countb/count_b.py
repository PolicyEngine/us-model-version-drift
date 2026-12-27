"""On a GitHub runner: draw made-up New Mexico returns with a couple on them, run them on main, on the commit before, on the new commit and on a trial variant,
one version after the other, compare all with the lawful amounts and print counts and at most 200 losers. Then run the test files on each version and without each condition."""
import collections, json, os, pathlib, random, subprocess, sys, time

C = pathlib.Path(os.environ["COUNTDIR"]); sys.path.insert(0, str(C))
from homes import RELATIVE, WORKER, draw, gains_deduction, household, member, tax

CORE = next(p for p in sys.path if "/runtime/core-" in p)
W = pathlib.Path("/w/tmp/countb"); W.mkdir(parents=True, exist_ok=True)
word = lambda n: (C / n).read_text().split()[0]
FILERS = "policyengine_us/variables/gov/states/nm/tax/income/_filers.py"
NM = "policyengine_us/tests/policy/baseline/gov/states/nm/tax/income"
FILES = ("deductions/nm_net_capital_gains_deduction.yaml", "deductions/nm_medical_care_expense_deduction.yaml", "credits/nm_ctc_qualifying_children.yaml", "deductions/certain_dependents/nm_deduction_for_certain_dependents.yaml")
say = lambda *a: print(*a, flush=True)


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
trees = {"main": tree("main", word("c_main.txt")), "before": tree("before", public, "old.patch", "old_tree.txt"), "new": tree("new", public, "new.patch", "new_tree.txt"), "trial": tree("trial", public, "new.patch", "new_tree.txt")}
source = (trees["new"] / FILERS).read_text()
ENOUGH = "    enough_income = tax_unit.any(couple & (income >= irs.income.exemption.amount))\n"
assert source.count(ENOUGH) == 1
# The trial isn't part of the commit: only a spouse who can't be a qualifying child of another member counts, one older than everybody else and not disabled.
(trees["trial"] / FILERS).write_text(source.replace(ENOUGH, """    oldest_other = tax_unit.project(tax_unit.max(where(couple, 0, age)))
    no_child = (age > oldest_other) & ~person("is_permanently_and_totally_disabled", period)
    enough_income = tax_unit.any(couple & no_child & (income >= irs.income.exemption.amount))
"""))

# 1. The households
J = lambda people, couples, agi, year=2024, **m: [household("", year, people, couples, None, "JOINT", [agi], **m)]
w = lambda a, b, age=16, wages=75000, gains=15000, g17=0, **m: [member(age, wages, gains), member(a), member(b, 0, g17, **m)]
low = lambda gains, *more: [member(40), member(17, 0, gains), *more]
mine = {
    "E1 filer 16 whose spouse died, 75,000 + 15,000, dependents 40+17 (law 6,000 / 2,081.20)": J(w(40, 17), [[1, 2]], 90000),
    "E2 filer 16, 40,000 + 35,000, dependents 40+17 (law 14,000 / 954.20)": J(w(40, 17, 16, 40000, 35000), [[1, 2]], 75000),
    "E3 filer 17, 72,000, the dependent of 17 has 4,500 of gains (law 0 / 1,493.20)": J(w(40, 17, 17, 72000, 0, 4500), [[1, 2]], 72000),
    "E4 filer 18, dependents 40+17 (law 6,000 / 2,081.20)": J(w(40, 17, 18), [[1, 2]], 90000),
    "E6 filer 16, dependents 28+17 (law 6,000 / 2,081.20)": J(w(28, 17), [[1, 2]], 90000),
    "E7 filer 16, dependents 27+17 (law 6,000 / 2,081.20)": J(w(27, 17), [[1, 2]], 90000),
    "E9 filer 16, dependents 40+17, 2026 (law 2,500)": J(w(40, 17), [[1, 2]], 90000, 2026),
    "F1 couple 40+17 files, child 16 with 8,000 of wages (law 6,000 / 2,174.20)": J([member(40, 75000), member(17, 0, 15000), member(16, 8000)], [[0, 1]], 90000),
    "G1 head of 20 entered, 80,000, spouse 17 with 10,000, sibling 16 (law 4,000)": J([member(20, 80000, 0, is_tax_unit_head=True), member(17, 0, 10000), member(16)], [[0, 1]], 90000),
    "G3 the same, every role entered (law 4,000)": J([member(20, 80000, 0, tax_unit_role_input="HEAD"), member(17, 0, 10000, tax_unit_role_input="SPOUSE"), member(16, tax_unit_role_input="DEPENDENT")], [[0, 1]], 90000),
    "S1 17+16 on one separate return, 80,000 + 100,000 (law 40,000 / 2 = 20,000 / 6,920.60)": [household("", 2024, [member(17, 80000, 100000), member(16)], [[0, 1]], None, "SEPARATE", [180000])],
    "S2 the same, 100,000 of gains, no wages (law 3,000.60)": [household("", 2024, [member(17, 0, 100000), member(16)], [[0, 1]], None, "SEPARATE", [100000])],
    "N1 couple 40+17 alone, 5,049.99 of gains (law 2,020)": J(low(5049.99), [[0, 1]], 5049.99),
    "N2 the same with a child of 16, 5,049.99": J(low(5049.99, member(16)), [[0, 1]], 5049.99),
    "N3 the same, 5,050": J(low(5050, member(16)), [[0, 1]], 5050),
    "N4 the same, 5,050.01": J(low(5050.01, member(16)), [[0, 1]], 5050.01),
    "N5 the same for 2026, 5,299.99": J(low(5299.99, member(16)), [[0, 1]], 5299.99, 2026),
    "N6 the same for 2026, 5,300": J(low(5300, member(16)), [[0, 1]], 5300, 2026),
    "Q1 filer 18 whose spouse died, 75,000 + 15,000, sibling 17 with 10,000 of gains, the sibling's spouse 40 (law 6,000 / 1,978.20)": J(w(40, 17, 18, 75000, 15000, 10000), [[1, 2]], 90000),
    "Q2 filer 18, 40,000 + 35,000, sibling 17 with 5,050, the sibling's spouse 40 (law 14,000 / 747.20)": J(w(40, 17, 18, 40000, 35000, 5050), [[1, 2]], 75000),
    "Q3 filer 18, 150,000, sibling 17 with 100,000 of gains, the sibling's spouse 40 (law 0)": J(w(40, 17, 18, 150000, 0, 100000), [[1, 2]], 150000),
    "Q4 filer 16, 75,000 + 15,000, disabled sibling 17 with 10,000, the sibling's spouse 40 (law 6,000 / 1,978.20)": J(w(40, 17, 16, 75000, 15000, 10000, is_permanently_and_totally_disabled=True), [[1, 2]], 90000),
    "Q5 the twin of Q1: couple 40+17 files, 75,000 of wages of the older, 15,000 of gains of the younger, child 18 (law 6,000 / 2,174.20)": J([member(40, 75000), member(17, 0, 15000), member(18)], [[0, 1]], 90000),
}
calls = mine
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
rng = random.Random(1327_2); more = []
for i in range(112):  # new kinds: a dependent who is a qualifying child has no income limit
    year = (2023, 2024, 2025, 2026)[i % 4]; wages, own = pick(60000, 160000), rng.choice((0, pick(0, 40000))); theirs = pick(RELATIVE[year], 40000); law = gains_deduction(year, own); a = rng.randint(35, 60)
    filer = member(18, wages, own) if i % 2 else member(rng.randint(19, 23), wages, own, is_full_time_student=True); owes = (law, tax(year, "JOINT", wages + own, law, 2, 1))
    more.append(household("filer of 18, or student of 19 to 23, whose spouse died, sibling of 17 with income and the sibling's spouse of 35 to 60", year, [filer, member(a), member(17, 0, theirs)], [[1, 2]], [owes], "JOINT", [wages + own]))
    more.append(household("filer of 15 to 17 whose spouse died, disabled sibling of 17 with income and the sibling's spouse of 35 to 60", year, [member(rng.randint(15, 17), wages, own), member(a), member(17, 0, theirs, is_permanently_and_totally_disabled=True)], [[1, 2]], [owes], "JOINT", [wages + own]))
    two = rng.choice((0, pick(0, 20000))); full = gains_deduction(year, own + two); income = wages + own + two; files = (full, tax(year, "JOINT", income, full, 1, 1)); child = member(rng.randint(17, 18), rng.choice((0, pick(100, 9000))))
    more.append(household("couple of 35 to 60 and 17 files, the older one works, child of 17 or 18", year, [member(a, wages, own), member(17, 0, two), child], [[0, 1]], [files], "JOINT", [income]))
    more.append(household("the same, only the spouse of 17 has income", year, [member(a), member(17, wages, own + two), child], [[0, 1]], [files], "JOINT", [income]))
    small, less = pick(0, 2500), pick(0, 2500)
    more.append(household("adult of 18 to 60 and spouse of 15 to 17 with little income, nobody else", year, [member(rng.randint(18, 60), less), member(rng.randint(15, 17), 0, small)], [[0, 1]], [(gains_deduction(year, small), None)], "JOINT", [less + small]))
first = draw(); assert (len(first), len(family), len(more)) == (2464, 448, 560)
drawn = [*first, *family, *more]; groups = {}
for n, x in enumerate(drawn): groups.setdefault((x["year"], x["status"] is None, x["agi"] is None, "head_of_household_eligible" in x["more"]), []).append(n)
jobs = [*calls.values(), *([drawn[n] for n in g] for g in groups.values())]; (W / "jobs.json").write_text(json.dumps(jobs)); got = {}
for name, t in trees.items():
    began = time.time(); done = python(t, WORKER, W / "jobs.json", W / f"{name}.json"); assert done.returncode == 0, (name, done.stderr[-2500:])
    got[name] = json.loads((W / f"{name}.json").read_text()); say(name, "ran", round(time.time() - began), "s")
say("\nNAMED: deduction / state tax after credits: main ; before ; new ; trial")
for n, label in enumerate(calls): say(f"{label}: " + "  ;  ".join(" | ".join(f"{d:,.2f} / {t:,.2f}" for d, t in zip(*got[name][n])) for name in trees))
values = {name: {} for name in trees}
for name in trees:
    for g, (deduction, owed) in zip(groups.values(), got[name][len(calls):]):
        at = 0
        for n in g: size = len(drawn[n]["units"]); values[name][n] = (deduction[at : at + size], owed[at : at + size]); at += size

# 2. The count
tab, losers = collections.defaultdict(collections.Counter), []; others = ("before", "new", "trial")
for n, x in enumerate(drawn):
    total = "All 2,464" if n < 2464 else "All 448 of the family" if n < 2912 else "All 560 more"
    for part, q in ((0, "D"), (1, "F")):
        step = lambda a, b: max(abs(i - j) for i, j in zip(values[a][n][part], values[b][n][part]))
        for kind in (x["kind"], total):
            c = tab[kind]; c[q, "all"] += 1; c[q, "new-main"] += step("new", "main") > 0.02; c[q, "new-before"] += step("new", "before") > 0.02
        law = [v[part] for v in x["law"]]
        if None in law: continue
        far = {name: max(abs(a - b) for a, b in zip(values[name][n][part], law)) for name in trees}; ok = {name: far[name] < 0.02 for name in trees}
        for kind in (x["kind"], total):
            c = tab[kind]; c[q, "n"] += 1; back = ok["before"] and not ok["main"] and not ok["new"]; c[q, "back"] += back; c[q, "back at main"] += back and step("new", "main") < 0.02
            if back: c[q, "largest"] = max(c[q, "largest"], round(far["new"], 2))
            for name in others:
                c[q, name, ok["main"], ok[name]] += 1; away = far[name] - far["main"]; c[q, name, "further"] += away > 0.02; c[q, name, "closer"] += away < -0.02; c[q, name, "most"] = max(c[q, name, "most"], round(away, 2))
        if far["new"] > far["main"] + 0.02 or ok["main"] and not ok["new"]: losers.append((round(far["new"] - far["main"], 2), x["kind"], q, x["year"], json.dumps(x["people"]), x["agi"], law, values["main"][n], values["new"][n]))
say("\nCOUNT, deduction (D) and state tax after credits (F). For each: households with a lawful amount; then for before, new and trial: right in both, only now, only on main, in neither; further than main (most); closer. Then: new apart from main, new apart from before; right only before, of those back at main's amount, largest distance")
four = lambda c, q, name: " ".join(str(c[q, name, a, b]) for a, b in ((True, True), (False, True), (True, False), (False, False)))
for kind, c in tab.items():
    say(f"{kind} || " + " || ".join(f"{q} {c[q, 'n']} | " + " | ".join(f"{name} {four(c, q, name)}; {c[q, name, 'further']} ({c[q, name, 'most']}); {c[q, name, 'closer']}" for name in others) + f" | {c[q, 'new-main']}; {c[q, 'new-before']}; {c[q, 'back']}, {c[q, 'back at main']}; {c[q, 'largest']}" for q in "DF"))
losers.sort(key=lambda z: -z[0]); say(f"\nLOSERS on the new commit (further from the law than main, or right only on main): {len(losers)} by kind", dict(collections.Counter((x[1], x[2]) for x in losers)))
for x in losers[:40]: say(x)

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


failing = {}
for f in FILES:
    old, mid, now = (load(trees[t], f) for t in ("main", "before", "new")); assert not set(mid) - set(now) and all(now[n] == c for n, c in mid.items()) and all(now[n] == c for n, c in old.items()), f
    path = W / f.split("/")[-1]; path.write_text((trees["new"] / NM / f).read_text()); say(f"\nFILE {path.name}: cases on main {len(old)}, before {len(mid)}, new {len(now)}; none gone, no expected value changed")
    for name in ("main", "before", "trial") if f == FILES[0] else ("main",):
        last, text = cases(trees[name], path); bad = [n for n in now if f"Test '{n}'" in text]; say(f"  the new file on {name}: {last} | failed: new since main {sum(n not in old for n in bad)}, older {sum(n in old for n in bad)}", bad if name != "main" else "")
chosen = [c for n, c in load(trees["new"], FILES[0]).items() if n not in load(trees["main"], FILES[0])]; (W / "since-main.yaml").write_text(yaml.safe_dump(chosen, sort_keys=False)); say("\nEach condition: the", len(chosen), "cases of the gains file that are new since main")
gains = W / FILES[0].split("/")[-1]; RULE = "two_filers = any_couple & joint & (head_entered | ~others_can_file)"; OTHERS = "others_can_file = ~only_couple | tax_unit.any(~couple & ~much_younger)"; INCOME = "others_can_file |= has_adult & tax_unit.any(~couple) & ~enough_income"
WITHOUT = {
    "without the joint status": (RULE, "two_filers = any_couple & (head_entered | ~others_can_file)"),
    "without the only couple": (OTHERS, "others_can_file = tax_unit.any(~couple & ~much_younger)"),
    "without the twelve years": (OTHERS, "others_can_file = ~only_couple"),
    "eleven years": ("YEARS_YOUNGER_THAN_SPOUSE = 12", "YEARS_YOUNGER_THAN_SPOUSE = 11"),
    "without the entered role": (RULE, "two_filers = any_couple & joint & ~others_can_file"),
    "without the income condition": (INCOME, "others_can_file |= False"),
    "the income condition also without other members": (INCOME, "others_can_file |= has_adult & ~enough_income"),
    "the income condition also without an adult": (INCOME, "others_can_file |= tax_unit.any(~couple) & ~enough_income"),
}
for name, (old, new) in WITHOUT.items():
    assert source.count(old) == 1, name
    (trees["new"] / FILERS).write_text(source.replace(old, new)); last, text = cases(trees["new"], W / "since-main.yaml"); say(f"\nCASES {name}: {last}"); [say("   failed:", n) for n in load(trees["new"], FILES[0]) if f"Test '{n}'" in text]
(trees["new"] / FILERS).write_text(source); say("COUNT DONE")
