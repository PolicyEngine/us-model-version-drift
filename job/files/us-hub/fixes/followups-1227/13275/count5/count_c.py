"""On a GitHub runner: made-up New Mexico households with lawful amounts worked out apart from the model, on main, on an earlier draft ('before') and on the new commit, one after the other.
Prints counts, at most 200 losers and households by hand. Then the formula check."""
import collections, json, os, pathlib, random, subprocess, sys, time

C = pathlib.Path(os.environ["COUNTDIR"]); sys.path.insert(0, str(C))
CORE = next(p for p in sys.path if "/runtime/core-" in p)
W = pathlib.Path("/w/tmp/countc"); W.mkdir(parents=True, exist_ok=True)
word = lambda n: (C / n).read_text().split()[0]; say = lambda *a: print(*a, flush=True)
FILERS = "policyengine_us/variables/gov/states/nm/tax/income/_filers.py"
NM = "policyengine_us/tests/policy/baseline/gov/states/nm"
GAINS = NM + "/tax/income/deductions/nm_net_capital_gains_deduction.yaml"

# The law, typed from 2019 HB6, 2023 HB547, 2024 HB252 and the revenue procedures.
SINGLE = {2018: 12000, 2019: 12200, 2023: 13850, 2024: 14600, 2025: 15750, 2026: 16100}
HEAD = {2023: 20800, 2024: 21900, 2025: 23625, 2026: 24150}
LIMIT = {2019: 4200, 2023: 4700, 2024: 5050, 2025: 5200, 2026: 5300}
CHILD = {2023: (600, 400, 200, 100, 75, 50, 25), 2024: (622, 414, 207, 103, 77, 51, 25), 2025: (637, 424, 212, 106, 79, 53, 26), 2026: (656, 437, 218, 109, 82, 54, 27)}
UNTIL_2024 = {"S": ((0, .017), (5500, .032), (11000, .047), (16000, .049), (210000, .059)), "J": ((0, .017), (8000, .032), (16000, .047), (24000, .049), (315000, .059)), "M": ((0, .017), (4000, .032), (8000, .047), (12000, .049), (157500, .059))}
FROM_2025 = {"S": ((0, .015), (5500, .032), (16500, .043), (33500, .047), (66500, .049), (210000, .059)), "J": ((0, .015), (8000, .032), (25000, .043), (50000, .047), (100000, .049), (315000, .059)), "M": ((0, .015), (4000, .032), (12500, .043), (25000, .047), (50000, .049), (157500, .059))}


def cut(year, gains):
    gains = max(gains, 0)
    return min(gains, 2500.0) if year >= 2025 else max(0.4 * gains, min(gains, 1000.0))


def credit(year, agi): return CHILD[year][sum(agi > x for x in (25000, 50000, 75000, 100000, 200000, 350000))]


def owed(year, status, agi, off, dependents, children, credit_agi=None):
    """Tax after the child credit. Only used above 76,000, where no other credit reaches."""
    if agi <= 76000: return None
    std = {"SINGLE": SINGLE, "SEPARATE": SINGLE, "HEAD_OF_HOUSEHOLD": HEAD}.get(status); std = std[year] if std else 2 * SINGLE[year]
    more = 4000 * max(dependents - 1, 0) if status in ("JOINT", "HEAD_OF_HOUSEHOLD") else 0
    base = max(agi - std - more - off, 0); table = (FROM_2025 if year >= 2025 else UNTIL_2024)["S" if status == "SINGLE" else "M" if status == "SEPARATE" else "J"]
    tax = 0.0
    for n, (start, rate) in enumerate(table):
        end = table[n + 1][0] if n + 1 < len(table) else float("inf"); tax += rate * max(min(base, end) - start, 0)
    share = 0.5 if status == "SEPARATE" else 1
    return tax - share * children * credit(year, credit_agi if credit_agi is not None else agi)


def one(age, wages=0, gains=0, **more): return {"age": age, "employment_income": wages, "long_term_capital_gains": gains, **more}


def home(kind, year, units, couples, status, agi, law):
    """units: lists of people entries. couples: pairs of the same entries. law: (deduction, tax) for each return, None where it isn't worked out."""
    people = [p for u in units for p in u]; at = lambda p: next(i for i, q in enumerate(people) if q is p)
    return dict(kind=kind, year=year, people=people, units=[[at(p) for p in u] for u in units], couples=[[at(p) for p in c] for c in couples], status=status, agi=agi, law=law)


def drawn(seed=20270102):
    rng = random.Random(seed); out = []
    R = lambda low, high, step=100: rng.randrange(low, high + 1, step); chance = lambda p: rng.random() < p
    split = lambda total: (0, total) if chance(0.5) else (total, 0) if chance(0.5) else (lambda w: (w, total - w))(R(0, total))
    PDT = "is_permanently_and_totally_disabled"
    for i in range(480):  # a: an older sibling, married to somebody on another return, half of whose income is the spouse's
        year = 2023 + i % 4; limit = LIMIT[year]; age = rng.randint(12, 16); wages, own = R(77000, 160000), R(0, 40000) if chance(0.5) else 0
        filer = one(age, wages, own); total = R(100, 2 * limit - 100); sibling = one(rng.randint(age + 1, 17), *split(total)); spouse = one(rng.randint(18, 24)); more = [one(rng.randint(1, age - 1))] if chance(0.3) else []
        status = ("SINGLE", "HEAD_OF_HOUSEHOLD")[i // 4 % 2]; agi = wages + own; off = cut(year, own)
        out.append(home(f"a. filer of 12 to 16, {status}, claims an older sibling whose spouse files another return, income up to 2x the limit", year, [[filer, sibling, *more], [spouse]], [[sibling, spouse]], [status, "SEPARATE"], [agi, total / 2], [(off, owed(year, status, agi, off, 1 + len(more), len(more))), (None, None)]))
    for i in range(240):  # b: a younger sibling is a qualifying child
        year = 2023 + i % 4; age = rng.randint(16, 17); wages, own = R(77000, 160000), R(0, 40000) if chance(0.5) else 0
        filer = one(age, wages, own); total = R(0, 60000); sibling = one(rng.randint(15, age - 1), *split(total)); spouse = one(rng.randint(18, 24)); status = ("SINGLE", "HEAD_OF_HOUSEHOLD")[i // 4 % 2]; agi = wages + own; off = cut(year, own)
        out.append(home("b. filer of 16 or 17 claims a younger sibling whose spouse files another return", year, [[filer, sibling], [spouse]], [[sibling, spouse]], [status, "SEPARATE"], [agi, total / 2], [(off, owed(year, status, agi, off, 1, 1)), (None, None)]))
    for i in range(240):  # c: a parent under 18 whose spouse files another return
        year = 2023 + i % 4; limit = LIMIT[year]; low = i // 4 % 2; total = R(limit, 2 * limit - 100) if low else R(77000, 160000); wages, own = split(total) if low else (lambda g: (total - g, g))(R(0, 40000))
        parent = one(rng.randint(15, 17), wages, own); spouse = one(rng.randint(18, 24)); off = cut(year, own)
        out.append(home(f"c. parent of 15 to 17 files as head of household with a baby, the spouse files another return, {'income of 1x to 2x the limit' if low else 'high income'}", year, [[parent, one(rng.randint(0, 2))], [spouse]], [[parent, spouse]], ["HEAD_OF_HOUSEHOLD", "SEPARATE"], [total, 0], [(off, owed(year, "HEAD_OF_HOUSEHOLD", total, off, 1, 1)), (None, None)]))
    for i in range(360):  # d: two separate returns
        year = 2023 + i % 4; limit = LIMIT[year]; low = i // 4 % 2; where = i // 8 % 3
        total = R(limit, 2 * limit - 100) if low else R(77000, 160000); wages, own = split(total) if low else (lambda g: (total - g, g))(R(0, 40000)); theirs = R(0, 30000) if chance(0.6) else 0; pay = R(77000, 120000)
        young = one(rng.randint(15, 17), wages, own); old = one(rng.randint(17, 24), pay, theirs); baby = [one(rng.randint(0, 2))]; joint = cut(year, own + theirs) / 2; both = total + pay + theirs
        out.append(home(f"d. separate returns of 15 to 17 and 17 to 24, {('no child', 'child on the younger return', 'child on the older return')[where]}, the younger has {'1x to 2x the limit' if low else 'high income'}", year, [[young, *(baby if where == 1 else [])], [old, *(baby if where == 2 else [])]], [[young, old]], ["SEPARATE", "SEPARATE"], [total, pay + theirs],
            [(joint, owed(year, "SEPARATE", total, joint, 0, int(where > 0), both)), (joint, owed(year, "SEPARATE", pay + theirs, joint, 0, int(where > 0), both))]))
    for i in range(240):  # e: the filer files separately too
        year = 2023 + i % 4; limit = LIMIT[year]; age = rng.randint(14, 17); wages, own = R(77000, 160000), R(0, 40000) if chance(0.5) else 0; theirs = R(0, 20000) if chance(0.5) else 0; pay = R(0, 60000)
        filer, partner = one(age, wages, own), one(rng.randint(18, 24), pay, theirs); years = rng.randint(15, 17); total = R(100, 2 * limit - 100); sibling, spouse = one(years, *split(total)), one(rng.randint(18, 24)); joint = cut(year, own + theirs) / 2; both = wages + own + pay + theirs
        out.append(home("e. filer of 14 to 17 files separately, claims a sibling whose spouse files a third return", year, [[filer, sibling], [partner], [spouse]], [[filer, partner], [sibling, spouse]], ["SEPARATE"] * 3, [wages + own, pay + theirs, total / 2], [(joint, owed(year, "SEPARATE", wages + own, joint, 0, 1, both)), (joint, owed(year, "SEPARATE", pay + theirs, joint, 0, 1, both)), (None, None)]))
    for i in range(360):  # f: a filer whose spouse died in the year and a married couple as dependents
        year = 2023 + i % 4; limit = LIMIT[year]; age = rng.randint(15, 23); student = {"is_full_time_student": True} if age > 18 else {}; wages, own = R(77000, 160000), R(0, 40000) if chance(0.5) else 0
        filer = one(age, wages, own, **student); gone = age + rng.randint(-1, 6); which = i // 4 % 3; child = 0
        if which == 0:  # a sibling who is a qualifying child has any gains of their own; the spouse has little
            years = rng.randint(15, min(17, max(age, gone) - 1)) if max(age, gone) > 15 else 15; child = int(years < max(age, gone)); top = one(years, 0, rng.choice((0, R(limit, 90000))) if child else R(0, limit - 100)); other = one(rng.randint(18, 60), R(0, limit - 100) if child else 0)
        elif which == 1: top, other = one(rng.randint(35, 60), R(0, 2 * limit - 100)), one(rng.randint(15, 17))
        else: top, other = one(rng.randint(28, 60), 0, R(0, 90000), **{PDT: True}), one(rng.randint(15, 17)); child = 1
        if chance(0.5) and which == 1: top = one(top["age"], 0, 0); other = one(other["age"], 0, R(0, limit - 100))
        extra = [one(rng.randint(1, 10))] if chance(0.25) else []; agi = wages + own; off = cut(year, own)
        out.append(home(f"f. filer of 15 to 23 whose spouse died, claims {('a sibling of 15 to 17', 'a parent', 'a disabled sibling of 28 to 60')[which]} and the spouse", year, [[filer, top, other, *extra]], [[top, other]], ["JOINT"], [agi], [(off, owed(year, "JOINT", agi, off, 2 + len(extra), child + len(extra)))]))
    for i in range(360):  # g: the couple files
        year = 2023 + i % 4; limit = LIMIT[year]; old = one(rng.randint(18, 60), rng.choice((0, R(limit, 2 * limit - 100), R(2 * limit, 3 * limit), R(77000, 160000))), R(0, 30000) if chance(0.4) else 0, **({PDT: True} if chance(0.1) else {})); young = one(rng.randint(15, 17), rng.choice((0, 0, R(77000, 120000))), R(0, 60000) if chance(0.6) else 0)
        kids = [one(rng.randint(0, 18), 0, R(0, limit - 100) if chance(0.3) else 0) for _ in range(rng.choice((0, 1, 1, 2)))]; kids = [k for k in kids if k["age"] < max(old["age"], young["age"])]; own = old["long_term_capital_gains"] + young["long_term_capital_gains"]; agi = own + old["employment_income"] + young["employment_income"]; off = cut(year, own)
        out.append(home(f"g. couple of 18 to 60 and 15 to 17 files, {'others on the return' if kids else 'nobody else'}", year, [[old, young, *kids]], [[old, young]], ["JOINT"], [agi], [(off, owed(year, "JOINT", agi, off, len(kids), len(kids)))]))
    for i in range(240):  # h: nobody is married
        year = 2023 + i % 4; limit = LIMIT[year]; age = rng.randint(6, 17); wages, own = R(77000, 160000), R(0, 40000) if chance(0.6) else 0; filer = one(age, wages, own); others, child = [], 0
        for _ in range(rng.choice((1, 1, 2))):
            years = rng.randint(1, 17); disabled = chance(0.2); related = chance(0.8); qualifies = related and (years < age or disabled); others.append(one(years, 0, rng.choice((0, R(limit, 60000))) if qualifies else R(0, limit - 100), **({PDT: True} if disabled else {}), **({} if related else {"is_related_to_head_or_spouse": False}))); child += qualifies
        status = "HEAD_OF_HOUSEHOLD" if i // 4 % 2 and any("is_related_to_head_or_spouse" not in o for o in others) else "SINGLE"; agi = wages + own; off = cut(year, own)
        out.append(home("h. unmarried filer of 6 to 17 with one or two dependents of up to 17", year, [[filer, *others]], [], [status], [agi], [(off, owed(year, status, agi, off, len(others), child))]))
    for i in range(240):  # i: must not move
        year = 2023 + i % 4; wages, own = R(77000, 200000), R(0, 40000) if chance(0.6) else 0; agi = wages + own; off = cut(year, own); parent = one(rng.randint(36, 60), wages, own); child = one(rng.randint(15, 17), 0, R(0, 60000)); spouse = one(rng.randint(18, 24)); two = i // 4 % 2; other = [one(rng.randint(35, 60))] if two else []; status = "JOINT" if two else "HEAD_OF_HOUSEHOLD"
        out.append(home("i. one or two parents of 35 to 60 with a child of 15 to 17 whose spouse files another return (must not move)", year, [[parent, *other, child], [spouse]], [[child, spouse], *([[parent, other[0]]] if two else [])], [status, "SEPARATE"], [agi, 0], [(off, owed(year, status, agi, off, 1, 1)), (None, None)]))
    for i in range(240):  # j: a filer whose spouse died and an older sibling of 18 to 20 with a spouse of 15 to 17, both with less than the limit
        year = 2023 + i % 4; limit = LIMIT[year]; wages, own = R(77000, 160000), R(0, 40000) if chance(0.5) else 0; filer = one(rng.randint(15, 17), wages, own)
        top, other = one(rng.randint(18, 20), *split(R(0, limit - 100))), one(rng.randint(15, 17), *split(R(0, limit - 100))); agi = wages + own; off = cut(year, own)
        out.append(home("j. filer of 15 to 17 whose spouse died, claims a couple of 18 to 20 and 15 to 17 with less than the limit each", year, [[filer, top, other]], [[top, other]], ["JOINT"], [agi], [(off, owed(year, "JOINT", agi, off, 2, 0))]))
    for i in range(200):  # k: two spouses under 18 entered on one separate return
        year = 2023 + i % 4; a, b = one(rng.randint(15, 17), R(77000, 160000), R(0, 90000) if chance(0.7) else 0), one(rng.randint(15, 17), R(0, 20000) if chance(0.4) else 0, R(0, 40000) if chance(0.4) else 0)
        own = a["long_term_capital_gains"] + b["long_term_capital_gains"]; agi = own + a["employment_income"] + b["employment_income"]; off = cut(year, own) / 2
        out.append(home("k. two spouses of 15 to 17 alone on one separate return", year, [[a, b]], [[a, b]], ["SEPARATE"], [agi], [(off, owed(year, "SEPARATE", agi, off, 0, 0))]))
    for i in range(200):  # l: two couples under 18, the first one files
        year = 2023 + i % 4; limit = LIMIT[year]; a, b = one(17, R(77000, 160000), R(0, 40000) if chance(0.4) else 0), one(rng.randint(15, 17)); c, d = one(17, 0, R(0, limit - 100) if chance(0.7) else 0), one(rng.randint(15, 17))
        own = a["long_term_capital_gains"]; agi = own + a["employment_income"]; off = cut(year, own)
        out.append(home(f"l. two couples under 18 whose oldest members are both 17, the first has {'gains' if own else 'no gains'}", year, [[a, b, c, d]], [[a, b], [c, d]], ["JOINT"], [agi], [(off, owed(year, "JOINT", agi, off, 2, 0))]))
    for i in range(360):  # m: a couple under 18 files, with siblings or children
        year = 2023 + i % 4; limit = LIMIT[year]; a = one(rng.randint(16, 17), rng.choice((0, R(0, 2 * limit), R(77000, 120000))), R(0, 60000) if chance(0.5) else 0); b = one(rng.randint(15, a["age"]), R(0, 60000) if chance(0.3) else 0, R(0, 30000) if chance(0.3) else 0)
        kids = [one(rng.choice((0, 1, 2, rng.randint(3, 13), rng.randint(14, a["age"] - 1))), 0, R(0, 9000) if chance(0.3) else 0) for _ in range(rng.choice((1, 1, 2)))]; own = a["long_term_capital_gains"] + b["long_term_capital_gains"]; agi = own + a["employment_income"] + b["employment_income"]; off = cut(year, own)
        out.append(home("m. couple of 15 to 17 files with one or two younger members", year, [[a, b, *kids]], [[a, b]], ["JOINT"], [agi], [(off, owed(year, "JOINT", agi, off, len(kids), len(kids)))]))
    for i in range(360):  # n: an adult and a spouse under 18 file and have little income, a child or sibling can have more
        year = 2023 + i % 4; limit = LIMIT[year]; old = one(rng.randint(18, 60), R(0, 2 * limit - 100) if chance(0.6) else 0); young = one(rng.randint(15, 17), rng.choice((0, R(0, 15000))), R(0, 60000) if chance(0.5) else 0)
        kids = [one(rng.choice((0, 1, 2, rng.randint(3, 13), rng.randint(14, 17))), *(split(R(0, 40000)) if chance(0.4) else (0, 0))) for _ in range(rng.choice((1, 1, 2)))]; own = young["long_term_capital_gains"]; agi = own + old["employment_income"] + young["employment_income"]; off = cut(year, own)
        out.append(home("n. couple of 18 to 60 and 15 to 17 with little income files, others can have more", year, [[old, young, *kids]], [[old, young]], ["JOINT"], [agi], [(off, owed(year, "JOINT", agi, off, len(kids), len(kids)))]))
    return out


def more_drawn(seed=20271227):
    """o: a filer of 15 to 17 whose spouse died, with any income, claims a couple of 15 to 17. p: two couples under 18, and the dependents have more income than the filers."""
    rng = random.Random(seed); out = []
    R = lambda low, high, step=100: rng.randrange(low, high + 1, step); chance = lambda p: rng.random() < p
    for i in range(240):
        year = 2023 + i % 4; limit = LIMIT[year]; age = rng.randint(15, 17); gone = age + rng.randint(-1, 6); high = i // 4 % 2; wages, own = R(77000, 160000) if high else R(0, 76000), R(0, 40000) if chance(0.5) else 0
        filer = one(age, wages, own); top = one(rng.randint(15, 17)); child = int(top["age"] < max(age, gone)); top["long_term_capital_gains"] = rng.choice((0, R(limit, 120000))) if child else R(0, limit - 100); other = one(rng.randint(15, 17)); agi = wages + own; off = cut(year, own)
        out.append(home(f"o. filer of 15 to 17 whose spouse died, {'high' if high else 'lower'} income, claims a couple of 15 to 17", year, [[filer, top, other]], [[top, other]], ["JOINT"], [agi], [(off, owed(year, "JOINT", agi, off, 2, child))]))
    for i in range(120):
        year = 2023 + i % 4; a, b = one(17, R(1000, 60000), R(0, 40000) if chance(0.5) else 0), one(rng.randint(15, 17)); agi = a["employment_income"] + a["long_term_capital_gains"]; c, d = one(rng.choice((17, 17, 16)), 0, agi + R(100, 60000)), one(rng.randint(15, 16)); off = cut(year, a["long_term_capital_gains"])
        out.append(home("p. two couples under 18, the dependents have more income than the filers", year, [[a, b, c, d]], [[a, b], [c, d]], ["JOINT"], [agi], [(off, None)]))
    return out


WORKER = r"""
import json, sys
from policyengine_us import Simulation
jobs = json.load(open(sys.argv[1])); done = []
for job in jobs:
    s = {k: {} for k in ("people", "tax_units", "marital_units", "households", "families", "spm_units")}; y = job[0]["year"]
    for n, x in enumerate(job):
        names = [f"p{n}_{i}" for i in range(len(x["people"]))]
        for name, p in zip(names, x["people"]): s["people"][name] = {k: {y: v} for k, v in p.items()}
        paired = {i for c in x["couples"] for i in c}
        for g, c in enumerate(x["couples"] + [[i] for i in range(len(names)) if i not in paired]): s["marital_units"][f"m{n}_{g}"] = {"members": [names[i] for i in c]}
        for g, u in enumerate(x["units"]): s["tax_units"][f"t{n}_{g}"] = {"members": [names[i] for i in u], "filing_status": {y: x["status"][g]}, "adjusted_gross_income": {y: x["agi"][g]}}
        s["households"][f"h{n}"] = {"members": names, "state_code": {y: "NM"}}; s["families"][f"f{n}"] = {"members": names}; s["spm_units"][f"s{n}"] = {"members": names}
    sim = Simulation(situation=s)
    done.append([[round(float(v), 4) for v in sim.calculate(k, y)] for k in ("nm_net_capital_gains_deduction", "nm_income_tax", "nm_ctc")])
json.dump(done, open(sys.argv[2], "w"))
"""


def python(t, code, *args):
    start = f"import os, sys\nsys.path[:0] = [{CORE!r}, {str(t)!r}]\nos.chdir({str(t)!r})\n"
    return subprocess.run([sys.executable, "-I", "-B", "-c", start + code, *map(str, args)], capture_output=True, text=True)


def cases(t, path):
    done = python(t, f"""
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{str(path)!r}], {{'verbose': False}}))""")
    text = done.stdout + done.stderr
    return next((l.strip(" =") for l in reversed(text.splitlines()) if " passed" in l or " failed" in l), text[-1500:]), text


# Households by hand: people, returns, couples, status, adjusted gross income. The lawful amounts are typed in: deduction and state tax of the first return.
N = {}
def by_hand(label, d, t, year, units, couples, status, agi): N[label] = (d, t, home("", year, units, couples, status, agi, [(None, None)] * len(units)))
def apart(label, d, t, year, status, filer, sibling, spouse_agi, agi, more=()): x = one(20); by_hand(label, d, t, year, [[filer, sibling, *more], [x]], [[sibling, x]], [status, "SEPARATE"], [agi, spouse_agi])
apart("A1 2024 single filer of 16, 72,000 of wages; sibling of 17, 9,000 of community gains; the sibling's spouse of 20 has no income and files separately", 0, 2533.10, 2024, "SINGLE", one(16, 72000), one(17, 0, 9000), 4500, 72000)
for g in (5049.99, 5050, 10099.99, 10100, 10100.01): apart(f"A2 the same with {g:,.2f} of gains", 0 if g < 10100 else None, 2533.10 if g < 10100 else None, 2024, "SINGLE", one(16, 72000), one(17, 0, g), round(g / 2, 2), 72000)
apart("A3 the same with 9,000 of the sibling's wages instead of gains", 0, 2533.10, 2024, "SINGLE", one(16, 72000), one(17, 9000), 4500, 72000)
apart("A4 the same as A1, head of household", 0, 2046.90, 2024, "HEAD_OF_HOUSEHOLD", one(16, 72000), one(17, 0, 9000), 4500, 72000)
for w, t in ((40000, 965.10), (49500, 1430.60), (60000, 1945.10), (150000, 6355.10)): apart(f"A5 single filer of 16 with {w:,} of wages, sibling with 10,099 of gains", 0, t, 2024, "SINGLE", one(16, w), one(17, 0, 10099), 5049.5, w)
apart("A6 2023, 72,000 of wages, sibling with 9,000 of gains (4,500 is below 4,700)", 0, 2569.85, 2023, "SINGLE", one(16, 72000), one(17, 0, 9000), 4500, 72000)
apart("A7 2025, 72,000 of wages, sibling with 9,000 of gains (4,500 is below 5,200)", 0, 2234.75, 2025, "SINGLE", one(16, 72000), one(17, 0, 9000), 4500, 72000)
apart("A8 2026, 72,000 of wages, sibling with 9,000 of gains (4,500 is below 5,300)", 0, 2218.30, 2026, "SINGLE", one(16, 72000), one(17, 0, 9000), 4500, 72000)
apart("A9 2019, the first year, sibling with 8,000 of gains (4,000 is below 4,200)", 0, 2650.70, 2019, "SINGLE", one(16, 72000), one(17, 0, 8000), 4000, 72000)
apart("A10 2018, before the rule starts, the same", 0, 2660.50, 2018, "SINGLE", one(16, 72000), one(17, 0, 8000), 4000, 72000)
apart("A11 head of household of 16, 72,000 of wages, the sibling with 9,000 of gains and two siblings of 12 and 10", 0, 1240.90, 2024, "HEAD_OF_HOUSEHOLD", one(16, 72000), one(17, 0, 9000), 4500, 72000, (one(12), one(10)))
apart("A12 parent of 17 files as head of household, 80,000 of wages, 10,000 of gains, a baby, the spouse of 20 files another return", 4000, 2629.90, 2024, "HEAD_OF_HOUSEHOLD", one(1), one(17, 80000, 10000), 0, 90000)
for y, limit in ((2019, 4200), (2023, 4700), (2025, 5200), (2026, 5300)):
    for g in (round(2 * limit - 0.01, 2), 2 * limit, 2 * limit + 0.01): apart(f"E1 {y}, single filer of 16, 72,000 of wages, sibling of 17 with {g:,.2f} of gains whose spouse files another return", 0 if g < 2 * limit else None, None, y, "SINGLE", one(16, 72000), one(17, 0, g), round(g / 2, 2), 72000)
def parent(label, d, t, year, status, wages, gains, other=(0, 0)):
    p, x = one(17, wages, gains), one(20, *other); by_hand(label, d, t, year, [[p, one(1)], [x]], [[p, x]], [status, "SEPARATE"], [round(wages + gains, 2), sum(other)])
for y, limit in ((2024, 5050), (2025, 5200), (2026, 5300)):
    for g in (round(2 * limit - 0.01, 2), 2 * limit, 2 * limit + 0.01): parent(f"E2 {y}, parent of 17 with a baby, head of household, {g:,.2f} of gains, the spouse of 20 files another return", round(0.4 * g, 2) if y < 2025 else 2500, None, y, "HEAD_OF_HOUSEHOLD", 0, g)
parent("E3 2024, the same with 5,049.99 of gains", 2020, None, 2024, "HEAD_OF_HOUSEHOLD", 0, 5049.99); parent("E3 2024, the same with 5,050 of gains", 2020, None, 2024, "HEAD_OF_HOUSEHOLD", 0, 5050)
parent("E4 2024, parent of 17 with a baby and 7,000 of wages, separate returns, the spouse of 20 has 10,000 of wages (law: half of 622 each)", 0, None, 2024, "SEPARATE", 7000, 0, (10000, 0))
parent("E5 2024, parent of 17 with a baby and 10,000 of gains, separate returns, the spouse of 20 has 100,000 of wages (law: 2,000 and 2,000)", 2000, None, 2024, "SEPARATE", 0, 10000, (100000, 0))
parent("E6 2024, parent of 17 with a baby and 10,100 of gains, separate returns, the spouse of 20 has 100,000 of wages (law: 2,020 and 2,020)", 2020, None, 2024, "SEPARATE", 0, 10100, (100000, 0))
couple = lambda label, d, t, year, old, young, *kids: by_hand(label, d, t, year, [[old, young, *kids]], [[old, young]], ["JOINT"], [sum(p["employment_income"] + p["long_term_capital_gains"] for p in (old, young))])
for w in (9399.99, 9400, 9400.01): couple(f"B1 2023, couple of 35 and 16, child of 13, the older earns {w:,.2f}, the younger has 6,000 of gains", 2400, None, 2023, one(35, w), one(16, 0, 6000), one(13))
for w in (10399.99, 10400, 10400.01): couple(f"B2 2025, couple of 35 and 16, child of 13, the older earns {w:,.2f}, the younger has 6,000 of gains", 2500, None, 2025, one(35, w), one(16, 0, 6000), one(13))
couple("B3 2024, couple of 35 and 16, child of 13, the older earns 80,000, the younger has 10,000 of gains", 4000, 2272.20, 2024, one(35, 80000), one(16, 0, 10000), one(13))
couple("B4 2018, the same", None, None, 2018, one(35, 80000), one(16, 0, 10000), one(13)); couple("B5 2019, the same", 4000, None, 2019, one(35, 80000), one(16, 0, 10000), one(13))
couple("B6 2024, B3, the older one is permanently disabled", 4000, 2272.20, 2024, one(35, 80000, is_permanently_and_totally_disabled=True), one(16, 0, 10000), one(13))
a, b = one(38), one(17, 0, 30000); by_hand("C1 2024, filer of 18 whose spouse died, 80,000 of wages, 20,000 of gains, sibling of 17 with 30,000 of gains and the sibling's spouse of 38", 8000, 2370.20, 2024, [[one(18, 80000, 20000), a, b]], [[a, b]], ["JOINT"], [100000])
a, b = one(17, 0, 25000), one(19); p, q = one(45, 90000, 12000), one(43); by_hand("D1 2024, parents of 45 and 43, 90,000 of wages, 12,000 of gains, child of 17 with 25,000 of gains whose spouse of 19 files another return, child of 12 (must not move)", 4800, 2574.00, 2024, [[p, q, a, one(12)], [b]], [[p, q], [a, b]], ["JOINT", "SEPARATE"], [102000, 0])


def joint(label, d, t, year, agi, *members, pairs): by_hand(label, d, t, year, [list(members)], [list(p) for p in pairs], ["JOINT"], [agi])
def widow(label, d, t, year, filer, top, other): joint(label, d, t, year, filer["employment_income"] + filer["long_term_capital_gains"], filer, top, other, pairs=[(top, other)])
widow("W1 filer of 15 whose spouse died, 100,000 of wages, 60,000 of gains, couple of 19 and 17", 24000, 4629.20, 2024, one(15, 100000, 60000), one(19), one(17))
for age in (15, 16, 17, 18): widow(f"W2 filer of {age} whose spouse died, 75,000 of wages, 15,000 of gains, couple of 19 and 17", 6000, 2081.20, 2024, one(age, 75000, 15000), one(19), one(17))
widow("W3 filer of 16, 40,000 of wages, 35,000 of gains, couple of 40 and 17", 14000, 954.20, 2024, one(16, 40000, 35000), one(40), one(17))
widow("W4 filer of 17, 150,000 of wages, dependents of 19 and of 17 with 100,000 of gains", 0, 5238.20, 2024, one(17, 150000), one(19), one(17, 0, 100000))
widow("W5 filer of 17, 75,000 of wages, dependents of 19 and of 17 with 100,000 of gains (the couple has more)", 0, None, 2024, one(17, 75000), one(19), one(17, 0, 100000))
widow("W6 filer of 17, 90,000 of wages, dependents of 19 and of 17 with 100,000 of gains (the couple has more)", 0, None, 2024, one(17, 90000), one(19), one(17, 0, 100000))
widow("W7 filer of 17, 90,000 of wages, a disabled sibling of 40 with 20,000 of gains and the spouse of 17", None, None, 2024, one(17, 90000), one(40, 0, 20000, is_permanently_and_totally_disabled=True), one(17))
for year, d, t in ((2023, 6000, None), (2025, 2500, None), (2026, 2500, None)): widow(f"W8 {year}, filer of 16, 75,000 of wages, 15,000 of gains, couple of 19 and 17", d, t, year, one(16, 75000, 15000), one(19), one(17))
def together(label, d, t, year, status, a, b): by_hand(label, d, t, year, [[a, b]], [[a, b]], [status], [sum(p["employment_income"] + p["long_term_capital_gains"] for p in (a, b))])
together("S1 spouses of 17 and 16 on one separate return, 80,000 of wages, 10,000 of gains", 2000, 3392.60, 2024, "SEPARATE", one(17, 80000, 10000), one(16))
together("S2 the same with 100,000 of gains", 20000, 6920.60, 2024, "SEPARATE", one(17, 80000, 100000), one(16)); together("S3 S1 in 2025", 1250, 3171.50, 2025, "SEPARATE", one(17, 80000, 10000), one(16)); together("S4 S1 in 2018", None, None, 2018, "SEPARATE", one(17, 80000, 10000), one(16))
together("S5 S1 with single status", 4000, 2375.20, 2024, "SINGLE", one(17, 80000, 10000), one(16)); together("S6 S1 with joint status", 4000, 2375.20, 2024, "JOINT", one(17, 80000, 10000), one(16))
p, x = one(16, 7000), one(17, 0, 100000); by_hand("S7 separate returns: parent of 16 with a baby and 7,000 of wages; spouse of 17 with 100,000 of gains (law: 20,000 each, the spouse owes 2,962.10)", 20000, None, 2024, [[p, one(1)], [x]], [[p, x]], ["SEPARATE", "SEPARATE"], [7000, 100000])
def couples(label, d, t, year, own, theirs):
    a, b, c, e = one(17, 100000, own), one(16), one(17, 0, theirs), one(15); joint(label, d, t, year, 100000 + own, a, b, c, e, pairs=[(a, b), (c, e)])
apart("A13 single filer of 16, 72,000 of wages, 10,000 of gains, sibling with 9,000 of gains", 4000, 2827.10, 2024, "SINGLE", one(16, 72000, 10000), one(17, 0, 9000), 4500, 82000)
apart("A14 the same, sibling with 4,000 of gains", 4000, 2827.10, 2024, "SINGLE", one(16, 72000, 10000), one(17, 0, 4000), 2000, 82000)
a, b, c = one(17, 5000, 20000), one(17), one(15, 30000); joint("X5 couple of 17 with 25,000, sibling of 15 with 30,000 of wages (keeps the model's roles)", 8000, None, 2024, 25000, a, b, c, pairs=[(a, b)])
f, a, b = one(17, 20000), one(17, 0, 30000), one(17); joint("X6 filer of 17 with 20,000 of wages whose spouse died claims a couple of 17 with 30,000 of gains", 0, None, 2024, 20000, f, a, b, pairs=[(a, b)])
f, a, b = one(16, 75000, 15000), one(19), one(17); joint("X7 W2 with entered AGI of 85,000 because of an IRA deduction", 6000, None, 2024, 85000, f, a, b, pairs=[(a, b)])
couples("T1 two couples of 17 and 16 and of 17 and 15, 100,000 of wages, the second has 4,500 of gains", 0, 2865.20, 2024, 0, 4500); couples("T2 the second has 50,000 of gains", 0, 2865.20, 2024, 0, 50000)
couples("T3 only the first has gains, 10,000", 4000, 3159.20, 2024, 10000, 0); couples("T4 only the first has gains, 100,000", 40000, 5805.20, 2024, 100000, 0)
f, a, b = one(17), one(17, 0, 4500), one(17); joint("X1 filer of 17 without entered income claims a couple of 17 with 4,500 of gains", 0, None, 2024, 60000, f, a, b, pairs=[(a, b)])
f, a, b = one(15), one(17, 80000, 10000), one(17); joint("X2 couple of 17 with a sibling of 15 without income", 4000, 2272.20, 2024, 90000, a, b, f, pairs=[(a, b)])
for w in (20000, 20000.01, 60000): a, b, c = one(40), one(17, 0, 50000), one(16, w + 30000); joint(f"X3 couple of 40 and 17 with 50,000 of gains, child of 16 with {w + 30000:,.2f} of wages", 20000, None, 2024, 50000, a, b, c, pairs=[(a, b)])
for w, year, limit in ((-0.01, 2024, 5050), (0, 2024, 5050), (0.01, 2024, 5050), (-0.01, 2026, 5300), (0, 2026, 5300)): a, b, c = one(40, round(2 * limit + w, 2)), one(17, 0, 50000), one(16, 80000); joint(f"X4 {year}, couple of 40 with {2 * limit + w:,.2f} of wages and 17 with 50,000 of gains, child of 16 with 80,000 of wages", 20000 if year < 2025 else 2500, None, year, round(2 * limit + w + 50000, 2), a, b, c, pairs=[(a, b)])


f, a, b = one(17, 60000), one(17, 0, 70000), one(17); joint("Y1 filer of 17 with 60,000 of wages whose spouse died claims a couple of 17 with 70,000 of gains", 0, None, 2024, 60000, f, a, b, pairs=[(a, b)])
f, a, b = one(17, 90000), one(17, 0, 100000), one(16); joint("Y2 the same with 90,000 of wages and 100,000 of gains (law: no qualifying child)", 0, 2375.20, 2024, 90000, f, a, b, pairs=[(a, b)])
f, a, b = one(16, 75000, 15000), one(40, 0, 20000, is_permanently_and_totally_disabled=True), one(17); joint("Y3 filer of 16, 75,000 of wages, 15,000 of gains, a disabled sibling of 40 with 20,000 of gains and the spouse of 17", 6000, 1978.20, 2024, 90000, f, a, b, pairs=[(a, b)])
f, a, b = one(23, 111200, 28800, is_full_time_student=True), one(37, 0, 44000, is_permanently_and_totally_disabled=True), one(16); joint("Y4 filer of 23, 111,200 of wages, 28,800 of gains, a disabled sibling of 37 with 44,000 of gains and the spouse of 16", 11520, 4183.72, 2024, 140000, f, a, b, pairs=[(a, b)])
a, b, c, e = one(17, 40000), one(16), one(17, 0, 50000), one(15); joint("Y5 two couples under 18, 40,000 of wages, the dependents have 50,000 of gains", 0, None, 2024, 40000, a, b, c, e, pairs=[(a, b), (c, e)])
a, b, c = one(17, 80000, 10000), one(16), one(15, 1000); joint("Y6 couple of 17 and 16 with 90,000, a sibling of 15 with 1,000 of wages", 4000, 2272.20, 2024, 90000, a, b, c, pairs=[(a, b)])
a, b, c = one(17, 80000, 10000), one(16), one(15, 1000); joint("Y7 Y6 with entered AGI of 85,000 because of an IRA deduction", 4000, None, 2024, 85000, a, b, c, pairs=[(a, b)])
a, b = one(40, 80000, 10000), one(17, 0, 5000); joint("Y8 couple of 40 and 17 alone", 6000, None, 2024, 95000, a, b, pairs=[(a, b)])


def tree(name, patch=None, want=None):
    t = W / name; git = lambda *a: subprocess.run(["git", "-C", str(t), *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", str(t)], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", str(t), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("c_main.txt")]).returncode: break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if patch: git("apply", "--index", str(C / patch)); have = git("write-tree"); assert have == word(want), "another tree"; say(name, "tree:", have)
    return t


if __name__ == "__main__":
    trees = {"main": tree("main"), "before": tree("before", "old.patch", "old_tree.txt"), "new": tree("new", "new.patch", "new_tree.txt")}
    homes = drawn(); assert len(homes) == 4120, len(homes); homes += more_drawn(); groups = {}
    for n, x in enumerate(homes): groups.setdefault(x["year"], []).append(n)
    (W / "jobs.json").write_text(json.dumps([*([x] for _, _, x in N.values()), *([homes[n] for n in g] for g in groups.values())])); got = {}
    for name, t in trees.items():
        began = time.time(); done = python(t, WORKER, W / "jobs.json", W / f"{name}.json"); assert done.returncode == 0, (name, done.stderr[-2500:]); got[name] = json.loads((W / f"{name}.json").read_text()); say(name, "ran", round(time.time() - began), "s")
    say("\nBY HAND: by law deduction / state tax || deduction / state tax / child credit for each return: main ; before ; new")
    for n, (label, (d, tax, _)) in enumerate(N.items()): say(f"{label}: {d} / {tax} || " + "  ;  ".join(" | ".join(f"{a:,.2f} / {b:,.2f} / {c:,.2f}" for a, b, c in zip(*got[name][n])) for name in trees))
    value = {name: {} for name in trees}
    for name in trees:
        for g, answer in zip(groups.values(), got[name][len(N):]):
            at = 0
            for n in g: size = len(homes[n]["units"]); value[name][n] = [v[at : at + size] for v in answer]; at += size
    tab, losers = collections.defaultdict(collections.Counter), {"before": [], "new": []}
    for n, x in enumerate(homes):
        for part, q in ((0, "D"), (1, "F")):
            use = [u for u, l in enumerate(x["law"]) if l[part] is not None]
            if not use: continue
            off = {name: max(abs(value[name][n][part][u] - x["law"][u][part]) for u in use) for name in trees}; ok = {name: off[name] < 0.02 for name in trees}
            for kind in (x["kind"], "ALL"):
                c = tab[kind]; c[q, "n"] += 1; back = ok["before"] and not ok["new"]; c[q, "back"] += back; c[q, "largest"] = max(c[q, "largest"], round(off["new"], 2) if back else 0); c[q, "at main"] += back and all(abs(value["new"][n][part][u] - value["main"][n][part][u]) < 0.02 for u in range(len(x["units"])))
                for name in ("before", "new"):
                    away = off[name] - off["main"]; c[q, name, ok["main"], ok[name]] += 1; c[q, name, "further"] += away > 0.02; c[q, name, "nearer"] += away < -0.02; c[q, name, "sum"] += off[name]; c[q, name, "sum main"] += off["main"]; c[q, name, "most"] = max(c[q, name, "most"], round(away, 2)); c[q, name, "moved"] += any(abs(value[name][n][part][u] - value["main"][n][part][u]) > 0.02 for u in range(len(x["units"])))
            for name in ("before", "new"):
                if off[name] > off["main"] + 0.02 or ok["main"] and not ok[name]: losers[name].append((round(off[name] - off["main"], 2), x["kind"], q, x["year"], json.dumps(x["people"]), x["status"], x["agi"], x["law"], value["main"][n][part], value[name][n][part]))
    say("\nCOUNT, deduction (D) and state tax (F): right in both, only now, only on main, in neither; further than main (most); moved")
    for kind, c in tab.items():
        say(f"{kind} || " + " || ".join(f"{q} {c[q, 'n']} | " + " | ".join(f"{name} " + " ".join(str(c[q, name, i, j]) for i, j in ((True, True), (False, True), (True, False), (False, False))) + f"; {c[q, name, 'further']} ({c[q, name, 'most']}); {c[q, name, 'moved']}" for name in ("before", "new")) + f" | right before, not now {c[q, 'back']} (at main's amount {c[q, 'at main']}, largest distance {c[q, 'largest']})" for q in "DF"))
    say("\nDISTANCE from the law, all households of a kind: nearer / further than main, sum on main, sum now")
    for kind, c in tab.items():
        say("DIST", kind, "||", " || ".join(f"{q} {name}: {c[q, name, 'nearer']} / {c[q, name, 'further']}, {c[q, name, 'sum main']:,.0f}, {c[q, name, 'sum']:,.0f}" for q in "DF" for name in ("before", "new")))
    for name, rows in losers.items():
        rows.sort(key=lambda z: -z[0]); say(f"\nLOSERS on {name}: {len(rows)}", dict(collections.Counter((x[1], x[2]) for x in rows)))
        for x in rows[:3] if name == "before" else rows[:60]: say(x)

    say("COUNT DONE")
    head, text = cases(trees["new"], trees["new"] / NM); say("NEW MEXICO'S FOLDER on the new commit:", head)
    say("\n".join(l for l in text.splitlines() if l.startswith("FAILED") or "is not close" in l or "AssertionError" in l)[:9000])
    files = (C / "tests.txt").read_text().split(); new = trees["new"]
    head, text = cases(new, new / next(f for f in files if f.endswith(".yaml"))); say("THE FEDERAL FILE on the new commit:", head)
    py = [f for f in files if f.endswith(".py")]; assert all((new / f).exists() for f in py)
    done = python(new, f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={new}', *{py!r}]))"); say("PYTHON TESTS on the new commit: rc", done.returncode, "files", len(py)); say((done.stdout + done.stderr)[-6000:])
    import runpy
    runpy.run_path(str(C / "formulas.py"), run_name="__main__")
