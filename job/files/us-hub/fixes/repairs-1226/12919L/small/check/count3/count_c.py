"""On a GitHub runner: joint returns that hold a couple of an adult and a spouse under 18 beside a much younger member. Who files: the couple, or the younger member whose spouse died in the year.
Main, the new commit and a trial repair, one after the other, with the lawful amounts by hand; then the 2,464 households of the earlier count and the YAML cases on the trial repair."""
import collections, json, os, pathlib, random, subprocess, sys, time

C = pathlib.Path(os.environ["COUNTDIR"]); sys.path.insert(0, str(C))
from homes import RELATIVE, WORKER, draw, gains_deduction, household, member, tax

CORE = next(p for p in sys.path if "/runtime/core-" in p)
W = pathlib.Path("/w/tmp/countc"); W.mkdir(parents=True, exist_ok=True)
word = lambda n: (C / n).read_text().split()[0]
FILERS = "policyengine_us/variables/gov/states/nm/tax/income/_filers.py"
NM = "policyengine_us/tests/policy/baseline/gov/states/nm/tax/income"
say = lambda *a: print(*a, flush=True)


def tree(name, sha, patch=None):
    t = W / name; git = lambda *a: subprocess.run(["git", "-C", str(t), *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", str(t)], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", str(t), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if patch:
        git("apply", "--index", str(patch)); have = git("write-tree"); assert have == word("new_tree.txt"), "another tree"; say(name, "tree:", have)
    return t


def python(t, code, *args):
    start = f"import os, sys\nsys.path[:0] = [{CORE!r}, {str(t)!r}]\nos.chdir({str(t)!r})\n"
    return subprocess.run([sys.executable, "-I", "-B", "-c", start + code, *map(str, args)], capture_output=True, text=True)


trees = {"main": tree("main", word("c_main.txt")), "public": tree("public", word("c_public.txt")), "new": tree("new", word("c_public.txt"), C / "new.patch"), "repair": tree("repair", word("c_public.txt"), C / "new.patch")}
f = trees["repair"] / FILERS; s = f.read_text()
old = "    others_can_file = ~only_couple | tax_unit.any(~couple & ~much_younger)\n"
assert s.count(old) == 1 and s.count("from policyengine_us.model_api import *\n") == 1
s = s.replace(old, old + """    # Beside an adult, another member can be the filer of any age above that line who claims
    # the couple. A dependent has less gross income than the exemption amount (IRC 152(d)(1)(B)).
    enough = dependent_positive_income(person, period, parameters) >= (
        parameters(period).gov.irs.income.exemption.amount
    )
    others_can_file |= has_adult & tax_unit.any(~couple) & ~tax_unit.any(couple & enough)
""").replace("from policyengine_us.model_api import *\n", "from policyengine_us.model_api import *\nfrom policyengine_us.variables.gov.irs.income.dependent_gross_income import (\n    dependent_positive_income,\n)\n")
f.write_text(s)

J = lambda people, couples, agi, year=2024, **m: [household("", year, people, couples, None, "JOINT", [agi], **m)]
w = lambda a, b, age=16, wages=75000, gains=15000, g17=0: [member(age, wages, gains), member(a), member(b, 0, g17)]
named = {
    "E1 filer 16 whose spouse died, 75,000 + 15,000, dependents 40+17 (law 6,000 / 2,081.20)": J(w(40, 17), [[1, 2]], 90000),
    "E2 filer 16, 40,000 + 35,000, dependents 40+17 (law 14,000 / 954.20)": J(w(40, 17, 16, 40000, 35000), [[1, 2]], 75000),
    "E3 filer 17, 72,000, the dependent of 17 has 4,500 of gains (law 0 / 1,493.20)": J(w(40, 17, 17, 72000, 0, 4500), [[1, 2]], 72000),
    "E4 filer 18, dependents 40+17 (law 6,000 / 2,081.20)": J(w(40, 17, 18), [[1, 2]], 90000),
    "E6 filer 16, dependents 28+17 (law 6,000 / 2,081.20)": J(w(28, 17), [[1, 2]], 90000),
    "E7 filer 16, dependents 27+17 (law 6,000 / 2,081.20)": J(w(27, 17), [[1, 2]], 90000),
    "E9 filer 16, dependents 40+17, 2026 (law 2,500)": J(w(40, 17), [[1, 2]], 90000, 2026),
    "F1 couple 40+17 files, child 16 with 8,000 of wages (law 6,000 / 2,174.20)": J([member(40, 75000), member(17, 0, 15000), member(16, 8000)], [[0, 1]], 90000),
    "G1 head of 20 entered, spouse 17, sibling 16 (law 4,000)": J([member(20, 80000, 0, is_tax_unit_head=True), member(17, 0, 10000), member(16)], [[0, 1]], 90000),
}
rng = random.Random(1327); pick = lambda low, high, step=100: rng.randrange(low, high, step); mine = []
for i in range(112):
    year = (2023, 2024, 2025, 2026)[i % 4]; wages, own = pick(60000, 160000), rng.choice((0, pick(0, 40000))); theirs = rng.choice((0, 0, pick(0, RELATIVE[year]))); law = gains_deduction(year, own)
    a, b, age = rng.randint(30, 60), rng.randint(15, 17), rng.randint(15, 18); people = [member(age, wages, own), member(a), member(b, 0, theirs)]
    mine.append(household("filer of 15 to 18 whose spouse died, married dependents of 30 to 60 and 15 to 17", year, people, [[1, 2]], [(law, tax(year, "JOINT", wages + own, law, 2))], "JOINT", [wages + own]))
    student = [member(rng.randint(19, 23), wages, own, is_full_time_student=True), member(rng.randint(35, 60)), member(b, 0, theirs)]
    mine.append(household("the same, the filer is a student of 19 to 23", year, student, [[1, 2]], [(law, tax(year, "JOINT", wages + own, law, 2))], "JOINT", [wages + own]))
    two = rng.choice((0, pick(0, 20000))); full = gains_deduction(year, own + two); income = wages + own + two; child = lambda: member(rng.randint(15, 18), rng.choice((0, pick(100, 9000))))
    files = (full, tax(year, "JOINT", income, full, 1, 1))
    mine.append(household("the couple of 30 to 60 and 15 to 17 files, child of 15 to 18", year, [member(a, wages, own), member(b, 0, two), child()], [[0, 1]], [files], "JOINT", [income]))
    small, less = pick(0, 2500), pick(0, 2500); full = gains_deduction(year, small)
    mine.append(household("the same couple with little income", year, [member(a, less, 0), member(b, 0, small), child()], [[0, 1]], [(full, None)], "JOINT", [less + small]))
drawn = [*mine, *draw()]; groups = {}
for n, x in enumerate(drawn): groups.setdefault((x["year"], x["status"] is None, x["agi"] is None, "head_of_household_eligible" in x["more"]), []).append(n)
got = {}
for name, t in trees.items():
    jobs = [*named.values()] if name == "public" else [*named.values(), *([drawn[n] for n in g] for g in groups.values())]
    (W / f"jobs-{name}.json").write_text(json.dumps(jobs)); began = time.time(); done = python(t, WORKER, W / f"jobs-{name}.json", W / f"{name}.json")
    assert done.returncode == 0, (name, done.stderr[-2500:]); got[name] = json.loads((W / f"{name}.json").read_text()); say(name, "ran", round(time.time() - began), "s")
say("\nNAMED: deduction / state tax after credits: main, public, new, repair")
for n, label in enumerate(named): say(f"{label}: " + "  ;  ".join(" | ".join(f"{d:,.2f} / {t:,.2f}" for d, t in zip(*got[name][n])) for name in trees))
runs = ("main", "new", "repair"); values = {name: {} for name in runs}
for name in runs:
    for g, (deduction, owed) in zip(groups.values(), got[name][len(named):]):
        at = 0
        for n in g: size = len(drawn[n]["units"]); values[name][n] = (deduction[at : at + size], owed[at : at + size]); at += size
tab, losers = collections.defaultdict(collections.Counter), []
for n, x in enumerate(drawn):
    kinds = (x["kind"], "All four new kinds" if n < len(mine) else "All 2,464")
    for part, q in ((0, "D"), (1, "F")):
        law = [v[part] for v in x["law"]]
        if None in law: continue
        far = {name: max(abs(a - b) for a, b in zip(values[name][n][part], law)) for name in runs}; ok = {name: far[name] < 0.02 for name in runs}
        for kind in kinds:
            c = tab[kind]; c[q, "n"] += 1
            for name in ("new", "repair"):
                c[q, name, ok["main"], ok[name]] += 1; more = far[name] - far["main"]; c[q, name, "further"] += more > 0.02
                c[q, name, "closer"] += more < -0.02; c[q, name, "most"] = max(c[q, name, "most"], round(more, 2))
        if far["new"] > far["main"] + 0.02: losers.append((round(far["new"] - far["main"], 2), x["kind"], q, x["year"], json.dumps(x["people"]), x["agi"], law, values["main"][n], values["new"][n]))
say("\nCOUNT, deduction (D) and state tax after credits (F): n || new: right in both, only now, only on main, in neither; further than main (most), closer || repair: the same")
for kind, c in tab.items():
    say(f"{kind} || " + " || ".join(f"{q} {c[q, 'n']}: " + " | ".join(f"{name} " + " ".join(str(c[q, name, a, b]) for a, b in ((True, True), (False, True), (True, False), (False, False))) + f"; further {c[q, name, 'further']} (most {c[q, name, 'most']}), closer {c[q, name, 'closer']}" for name in ("new", "repair")) for q in "DF"))
losers.sort(key=lambda z: -z[0]); say(f"\nLOSERS on the new commit: {len(losers)}, the first 12")
for x in losers[:12]: say(x)
for name in ("deductions/nm_net_capital_gains_deduction.yaml", "deductions/nm_medical_care_expense_deduction.yaml", "credits/nm_ctc_qualifying_children.yaml", "deductions/certain_dependents/nm_deduction_for_certain_dependents.yaml"):
    p = W / name.split("/")[-1]; p.write_text((trees["repair"] / NM / name).read_text())
    done = python(trees["repair"], f"""
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{str(p)!r}], {{'verbose': False}}))""")
    text = done.stdout + done.stderr
    say("CASES on the repair,", p.name, next((l.strip(" =") for l in reversed(text.splitlines()) if " passed" in l or " failed" in l), text[-900:]), [l.strip()[:150] for l in text.splitlines() if l.strip().startswith("Test '")])
say("COUNT DONE")
