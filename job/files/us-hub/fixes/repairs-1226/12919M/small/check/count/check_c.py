"""On a GitHub runner: made-up New Mexico returns of a check, drawn here and compared with lawful amounts that are worked out here, apart from the model.
Four versions, one after the other: main, the commit before, the new commit, a trial variant. Prints counts and at most 200 rows."""
import collections, json, os, pathlib, random, subprocess, sys, time

C = pathlib.Path(os.environ["COUNTDIR"])
CORE = next(p for p in sys.path if "/runtime/core-" in p)
W = pathlib.Path("/w/tmp/checkc"); W.mkdir(parents=True, exist_ok=True)
say = lambda *a: print(*a, flush=True)
word = lambda n: (C / n).read_text().split()[0]
FILERS = "policyengine_us/variables/gov/states/nm/tax/income/_filers.py"
GAINS = "policyengine_us/tests/policy/baseline/gov/states/nm/tax/income/deductions/nm_net_capital_gains_deduction.yaml"

# The law, typed from the acts and the revenue procedures. Joint returns only.
STD = {2019: 24400, 2023: 27700, 2024: 29200, 2025: 31500, 2026: 32200}
LIMIT = {2019: 4200, 2023: 4700, 2024: 5050, 2025: 5200, 2026: 5300}
CHILD = {2023: (600, 400, 200, 100, 75, 50, 25), 2024: (622, 414, 207, 103, 77, 51, 25), 2025: (637, 424, 212, 106, 79, 53, 26), 2026: (656, 437, 218, 109, 82, 54, 27)}


def deduction(year, gains):
    if gains <= 0: return 0.0
    return min(gains, 2500.0) if year >= 2025 else max(0.4 * gains, min(gains, 1000.0))


def owed(year, agi, gains_off, dependents, children):
    base = max(agi - STD[year] - gains_off - 4000 * max(dependents - 1, 0), 0)
    steps = ((8000, .015), (17000, .032), (25000, .043), (50000, .047), (215000, .049)) if year >= 2025 else ((8000, .017), (8000, .032), (8000, .047), (291000, .049))
    total = 0.0
    for width, rate in steps:
        part = min(base, width); total += part * rate; base -= part
    total += base * .059
    if year < 2023: return total
    row = sum(agi > x for x in (25000, 50000, 75000, 100000, 200000, 350000))
    return total - CHILD[year][row] * children


def person(age, wages=0, gains=0, **more):
    return {"age": age, "employment_income": wages, "long_term_capital_gains": gains, **more}


def home(kind, year, people, couple, agi, law, status="JOINT"):
    return dict(kind=kind, year=year, people=people, couple=couple, agi=agi, law=law, status=status)


WORKER = r"""
import json, sys
from policyengine_us import Simulation
jobs = json.load(open(sys.argv[1])); out = []
for job in jobs:
    s = {k: {} for k in ("people", "tax_units", "marital_units", "households", "families", "spm_units")}
    for n, x in enumerate(job):
        y = x["year"]; ids = [f"p{n}_{i}" for i in range(len(x["people"]))]
        for i, p in zip(ids, x["people"]): s["people"][i] = {k: {y: v} for k, v in p.items()}
        groups = ([x["couple"]] if x["couple"] else []) + [[i] for i in range(len(ids)) if i not in (x["couple"] or [])]
        for g, c in enumerate(groups): s["marital_units"][f"m{n}_{g}"] = {"members": [ids[i] for i in c]}
        t = {"members": ids}
        if x["status"]: t["filing_status"] = {y: x["status"]}
        if x["agi"] is not None: t["adjusted_gross_income"] = {y: x["agi"]}
        s["tax_units"][f"t{n}"] = t; s["households"][f"h{n}"] = {"members": ids, "state_code": {y: "NM"}}
        s["families"][f"f{n}"] = {"members": ids}; s["spm_units"][f"u{n}"] = {"members": ids}
    sim = Simulation(situation=s)
    out.append([[round(float(v), 4) for v in sim.calculate(k, y)] for k in ("nm_net_capital_gains_deduction", "nm_income_tax")])
json.dump(out, open(sys.argv[2], "w"))
"""


def tree(name, sha, patch=None, want=None):
    t = W / name; git = lambda *a: subprocess.run(["git", "-C", str(t), *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", str(t)], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", str(t), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if patch: git("apply", "--index", str(C / patch)); have = git("write-tree"); assert have == word(want), "another tree"; say(name, "tree:", have)
    return t


def python(t, code, *args):
    start = f"import os, sys\nsys.path[:0] = [{CORE!r}, {str(t)!r}]\nos.chdir({str(t)!r})\n"
    return subprocess.run([sys.executable, "-I", "-B", "-c", start + code, *map(str, args)], capture_output=True, text=True)


# 1. Households by hand. The lawful amounts are typed in, not computed.
N = {}
def named(label, year, people, couple, agi, d, t, status="JOINT"): N[label] = home(label, year, people, couple, agi, (d, t), status)
for cents in (5049.99, 5050, 5050.01): named(f"L1 couple 38+17, child 15; the older earns {cents:,.2f}, the younger has 3,000 of gains", 2024, [person(38, cents), person(17, 0, 3000), person(15)], [0, 1], cents + 3000, 1200, None)
for cents in (5199.99, 5200, 5200.01): named(f"L2 2025, couple 38+17, child 15; the younger has {cents:,.2f} of gains", 2025, [person(38), person(17, 0, cents), person(15)], [0, 1], cents, 2500, None)
for year in (2025, 2026): named(f"L3 the same with 5,250 of gains in {year}", year, [person(38), person(17, 0, 5250), person(15)], [0, 1], 5250, 2500, None)
for cents in (4199.99, 4200, 4200.01): named(f"L4 2019, the same with {cents:,.2f} of gains", 2019, [person(38), person(17, 0, cents), person(15)], [0, 1], cents, round(.4 * cents, 2), None)
for year in (2018, 2019): named(f"S1 {year}, couple 38+17, child 15; 60,000 of wages of the older, 12,000 of gains of the younger", year, [person(38, 60000), person(17, 0, 12000), person(15)], [0, 1], 72000, 4800 if year == 2019 else None, 1689.20 if year == 2019 else None)
named("S2 2026, couple 40+17, child 16; 75,000 of wages, 15,000 of gains of the younger", 2026, [person(40, 75000), person(17, 0, 15000), person(16)], [0, 1], 90000, 2500, 1879.10)
named("M1 two parents 45+43, 90,000 of wages, 12,000 of gains, children of 17 with 25,000 of gains and of 12 (must not move)", 2024, [person(45, 90000, 12000), person(43), person(17, 0, 25000), person(12)], [0, 1], 102000, 4800, 2574.00)
named("M2 widowed parent 45, 90,000 of wages, 12,000 of gains, child of 17 with 25,000 of gains (must not move)", 2024, [person(45, 90000, 12000), person(17, 0, 25000)], None, 102000, 4800, 2847.00)
W1 = lambda age, o, y, oi=0, yi=0, om={}, ym={}, w=75000, g=15000, fm={}: [person(age, w, g, **fm), person(o, 0, oi, **om), person(y, 0, yi, **ym)]
named("W1 filer 16 whose spouse died, parent 40 and the parent's spouse 17 (must not move)", 2024, W1(16, 40, 17), [1, 2], 90000, 6000, 2081.20)
named("W2 filer 18, sibling 17 with 10,000 of gains, the sibling's spouse 40", 2024, W1(18, 40, 17, 0, 10000), [1, 2], 90000, 6000, 1978.20)
named("W3 filer 17, sibling 16 with 10,000 of gains, the sibling's spouse 40", 2024, W1(17, 40, 16, 0, 10000), [1, 2], 90000, 6000, 1978.20)
named("W4 filer 18, disabled sibling 40 with 10,000 of gains, that sibling's spouse 17", 2024, W1(18, 40, 17, 10000, 0, dict(is_permanently_and_totally_disabled=True)), [1, 2], 90000, 6000, 1978.20)
named("W5 filer 18, sibling 17 with 5,049.99 of gains, the sibling's spouse 40", 2024, W1(18, 40, 17, 0, 5049.99), [1, 2], 90000, 6000, 1978.20)
named("W6 filer 18, sibling 17 with 5,050 of gains, the sibling's spouse 40", 2024, W1(18, 40, 17, 0, 5050), [1, 2], 90000, 6000, 1978.20)
named("W7 filer 18, 150,000 of wages, sibling 17 with 100,000 of gains, the sibling's spouse 40", 2024, W1(18, 40, 17, 0, 100000, w=150000, g=0), [1, 2], 150000, 0, 5238.20)
named("W8 disabled filer 30, 75,000 of wages, child 17 with 10,000 of gains, the child's spouse 45", 2024, W1(30, 45, 17, 0, 10000, fm=dict(is_permanently_and_totally_disabled=True)), [1, 2], 90000, 6000, 1978.20)
named("W9 filer 35, stepchild 17 with 10,000 of gains, the stepchild's spouse 50 (must not move)", 2024, W1(35, 50, 17, 0, 10000), [1, 2], 90000, 6000, 1978.20)
named("T1 couple 40+17, child 18, only the younger spouse has income: 75,000 of wages, 15,000 of gains", 2024, [person(40), person(17, 75000, 15000), person(18)], [0, 1], 90000, 6000, 2174.20)
named("B1 couple 20+17, baby 1, the younger has 3,000 of gains, nothing else", 2024, [person(20), person(17, 0, 3000), person(1)], [0, 1], 3000, 1200, None)
named("B2 couple 17+16, baby 1, the older has 3,000 of gains, nothing else", 2024, [person(17, 0, 3000), person(16), person(1)], [0, 1], 3000, 1200, None)

# 2. The draw
rng = random.Random(20261227); R = lambda lo, hi, step=100: rng.randrange(lo, hi + 1, step); draw = []
maybe = lambda chance, value: value() if rng.random() < chance else 0
DIS = dict(is_permanently_and_totally_disabled=True); EACH = 360
def files(kind, year, people, couple, filers, dependents, children):
    """The filers' own gains, income and dependents give the lawful amounts."""
    agi = sum(people[i]["employment_income"] + people[i]["long_term_capital_gains"] for i in filers)
    d = deduction(year, sum(people[i]["long_term_capital_gains"] for i in filers))
    draw.append(home(kind, year, people, couple, agi, (d, owed(year, agi, d, dependents, children) if agi > 76000 else None)))
for i in range(EACH):
    year = (2023, 2024, 2025, 2026)[i % 4]; lim = LIMIT[year]
    # a. A couple with children of up to 18 files. The income is little, near the limit, or high.
    o, y = rng.randint(18, 60), rng.randint(15, 17); level = rng.choice(("little", "near", "high", "high")); oldest_child = max(0, min(18, o - 15))
    if level == "little": a, b = person(o, R(0, lim - 200), 0), person(y, 0, R(0, lim - 200))
    elif level == "near": a, b = person(o, maybe(.5, lambda: lim + rng.choice((-1, 0, 1)))), person(y, 0, lim + rng.choice((-1, 0, 1)))
    else: a, b = person(o, maybe(.8, lambda: R(40000, 150000)), maybe(.5, lambda: R(0, 40000))), person(y, maybe(.4, lambda: R(1000, 90000)), maybe(.7, lambda: R(0, 40000)))
    kids = [person(rng.randint(0, oldest_child), maybe(.2, lambda: R(100, 9000)), maybe(.2, lambda: R(100, 20000))) for _ in range(rng.choice((1, 1, 2, 3)))]
    files("a. adult and spouse of 15 to 17 file, one to three children of up to 18", year, [a, b, *kids], [0, 1], [0, 1], len(kids), len(kids))
    # b. The same couple alone.
    files("b. adult and spouse of 15 to 17 file, nobody else", year, [dict(a), dict(b)], [0, 1], [0, 1], 0, 0)
    # c. A filer whose spouse died claims a parent of any age and the parent's spouse of 15 to 17, both under the limit, and perhaps younger siblings.
    f = rng.randint(15, 18); more = [person(rng.randint(0, f - 1), 0, maybe(.3, lambda: R(100, 20000))) for _ in range(rng.choice((0, 0, 1)))]; F = person(f, R(77000, 150000), maybe(.6, lambda: R(0, 40000)))
    files("c. filer of 15 to 18 whose spouse died, parent of 33 to 60 and the parent's spouse of 15 to 17 under the limit", year, [F, person(rng.randint(33, 60), 0, maybe(.4, lambda: R(0, lim - 100))), person(rng.randint(15, 17), 0, maybe(.4, lambda: R(0, lim - 100))), *more], [1, 2], [0], 2 + len(more), len(more))
    # d. A filer whose spouse died claims a younger sibling with or without income and the sibling's spouse of 18 to 60.
    f = rng.randint(16, 18); s = rng.randint(15, f - 1); F = person(f, R(77000, 150000), maybe(.6, lambda: R(0, 40000)))
    files("d. filer of 16 to 18 whose spouse died, younger sibling of 15 to 17 with or without income, the sibling's spouse of 18 to 60 under the limit", year, [F, person(rng.randint(18, 60)), person(s, 0, maybe(.7, lambda: R(0, 40000)))], [1, 2], [0], 2, 1)
    # e. Two parents or one whose spouse died, with teenagers who have gains.
    two = i % 2; p = [person(rng.randint(35, 60), R(77000, 150000), maybe(.6, lambda: R(0, 40000)))] + ([person(rng.randint(35, 60))] if two else [])
    teens = [person(rng.randint(13, 17), 0, R(0, 30000)) for _ in range(rng.choice((1, 2)))]
    files("e. parents of 35 to 60, one or both alive, children of 13 to 17 with gains", year, [*p, *teens], [0, 1] if two else None, list(range(len(p))), len(teens), len(teens))
    # f. A parent whose spouse died claims a married child of 17 and the child's spouse of 18 to 30 under the limit.
    files("f. parent of 35 to 60 whose spouse died, married child of 16 or 17, the child's spouse of 18 to 23", year, [person(rng.randint(36, 60), R(77000, 150000), maybe(.6, lambda: R(0, 40000))), person(rng.randint(18, 23), 0, maybe(.4, lambda: R(0, lim - 100))), person(rng.randint(16, 17), 0, maybe(.6, lambda: R(0, 30000)))], [1, 2], [0], 2, 1)
    # g. Two spouses under 18 and children of up to 2.
    a, b = person(17, maybe(.7, lambda: R(77000, 150000)), maybe(.7, lambda: R(0, 30000))), person(rng.randint(15, 16), 0, maybe(.4, lambda: R(0, 20000))); kids = [person(rng.randint(0, 2)) for _ in range(rng.choice((0, 1, 2)))]
    files("g. spouses of 17 and 15 or 16 file, up to two children of up to 2", year, [a, b, *kids], [0, 1], [0, 1], len(kids), len(kids))
assert len(draw) == 7 * EACH

public = word("c_public.txt")
trees = {"main": tree("main", word("c_main.txt")), "before": tree("before", public, "old.patch", "old_tree.txt"), "new": tree("new", public, "new.patch", "new_tree.txt"), "trial": tree("trial", public, "trial.patch", "trial_tree.txt")}
years = collections.defaultdict(list)
for n, x in enumerate(draw): years[x["year"]].append(n)
jobs = [[x] for x in N.values()] + [[draw[n] for n in g] for g in years.values()]; (W / "jobs.json").write_text(json.dumps(jobs)); got = {}
for name, t in trees.items():
    began = time.time(); done = python(t, WORKER, W / "jobs.json", W / f"{name}.json"); assert done.returncode == 0, (name, done.stderr[-2500:])
    got[name] = json.loads((W / f"{name}.json").read_text()); say(name, "ran", round(time.time() - began), "s")
say("\nBY HAND: household | by law | main | before | new | trial (deduction / state tax)")
for n, (label, x) in enumerate(N.items()): say(f"{label} | {x['law'][0]} / {x['law'][1]} | " + " | ".join(f"{got[v][n][0][0]:,.2f} / {got[v][n][1][0]:,.2f}" for v in trees))
at = {}
for g, ns in enumerate(years.values()):
    for k, n in enumerate(ns): at[n] = (len(N) + g, k)
tab = collections.defaultdict(collections.Counter); most = collections.Counter(); rows = []
for n, x in enumerate(draw):
    g, k = at[n]
    for part, q in ((0, "D"), (1, "T")):
        law = x["law"][part]
        if law is None: continue
        far = {v: abs(got[v][g][part][k] - law) for v in trees}; ok = {v: far[v] < .02 for v in trees}
        for kind in (x["kind"], "All"):
            c = tab[kind, q]; c["n"] += 1
            for v in ("before", "new", "trial"):
                c[v, ok["main"], ok[v]] += 1; c[v, "further"] += far[v] > far["main"] + .02; c[v, "closer"] += far[v] < far["main"] - .02; most[kind, q, v] = max(most[kind, q, v], round(far[v] - far["main"], 2))
        if far["new"] > far["main"] + .02 or (ok["main"] and not ok["new"]): rows.append((round(far["new"] - far["main"], 2), q, x["kind"][:2], x["year"], x["people"], x["agi"], law, got["main"][g][part][k], got["new"][g][part][k]))
say("\nCOUNT: right in both, only now, only on main, in neither; further from the law than main (most); closer")
for (kind, q), c in tab.items(): say(f"{kind} | {q} {c['n']} | " + " | ".join(f"{v}: {c[v, True, True]} {c[v, False, True]} {c[v, True, False]} {c[v, False, False]}; {c[v, 'further']} ({most[kind, q, v]}); {c[v, 'closer']}" for v in ("before", "new", "trial")))
say("\nFURTHER OR WRONG ONLY NOW, new commit:", len(rows), dict(collections.Counter((r[2], r[1]) for r in rows)))
for r in sorted(rows, key=lambda r: -r[0])[:30]: say(json.dumps(r))


def cases(t, path):
    done = python(t, f"""
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{str(path)!r}], {{'verbose': False}}))""")
    text = done.stdout + done.stderr
    return next((l.strip(" =") for l in reversed(text.splitlines()) if " passed" in l or " failed" in l), text[-1200:]), text


import yaml
path = W / "gains.yaml"; path.write_text((trees["trial"] / GAINS).read_text()); names = [c["name"] for c in yaml.safe_load(path.read_text())]
for v in ("new", "trial"):
    last, text = cases(trees[v], path); say(f"\nThe trial's {len(names)} cases on {v}: {last}"); [say("   failed:", n) for n in names if f"Test '{n}'" in text]
source = (trees["trial"] / FILERS).read_text(); line = "    others_can_file |= has_adult & tax_unit.any(~couple) & ~enough_income\n"; assert source.count(line) == 1
(trees["trial"] / FILERS).write_text(source.replace(line, line.replace("has_adult & ", ""))); last, text = cases(trees["trial"], path); say("\nThe trial without 'beside an adult':", last); [say("   failed:", n) for n in names if f"Test '{n}'" in text]
say("CHECK DONE")
