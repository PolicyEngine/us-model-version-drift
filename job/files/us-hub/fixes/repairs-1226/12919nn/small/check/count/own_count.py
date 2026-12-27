"""On a GitHub runner: made-up New Mexico homes in which somebody under 18 is married to a person on another return, and their neighbours.
The lawful amounts are worked out here, apart from the model. Main, the commit before the repair and the new commit run one after the other.
Every return is compared on its own. Prints counts, at most 60 losers and the homes by hand, then the gains cases on each tree."""
import collections, json, os, pathlib, random, subprocess, sys, time

C = pathlib.Path(os.environ["COUNTDIR"]); sys.path.insert(0, str(C))
CORE = next(p for p in sys.path if "/runtime/core-" in p)
W = pathlib.Path("/w/tmp/owncount"); W.mkdir(parents=True, exist_ok=True)
word = lambda n: (C / n).read_text().split()[0]; say = lambda *a: print(*a, flush=True)
GAINS = "policyengine_us/tests/policy/baseline/gov/states/nm/tax/income/deductions/nm_net_capital_gains_deduction.yaml"

# Typed from the revenue procedures, 2019 HB6 s. 12 and 14, 2023 HB547 s. 9, 2024 HB252 s. 5 and 8 and the 2024 and 2025 return packets.
LIMIT = {2019: 4200, 2023: 4700, 2024: 5050, 2025: 5200, 2026: 5300}
STD = {2023: (13850, 20800), 2024: (14600, 21900), 2025: (15750, 23625)}
KID = {2023: (600, 400, 200, 100, 75, 50, 25), 2024: (622, 414, 207, 103, 77, 51, 25), 2025: (637, 424, 212, 106, 79, 53, 26)}
# start of each band, tax up to there, rate
OLD = {"S": [(0, 0, .017), (5500, 93.5, .032), (11000, 269.5, .047), (16000, 504.5, .049), (210000, 10010.5, .059)],
       "J": [(0, 0, .017), (8000, 136, .032), (16000, 392, .047), (24000, 768, .049), (315000, 15027, .059)],
       "M": [(0, 0, .017), (4000, 68, .032), (8000, 196, .047), (12000, 384, .049), (157500, 7513.5, .059)]}
NEW = {"S": [(0, 0, .015), (5500, 82.5, .032), (16500, 434.5, .043), (33500, 1165.5, .047), (66500, 2716.5, .049), (210000, 9748, .059)],
       "J": [(0, 0, .015), (8000, 120, .032), (25000, 664, .043), (50000, 1739, .047), (100000, 4089, .049), (315000, 14624, .059)],
       "M": [(0, 0, .015), (4000, 60, .032), (12500, 332, .043), (25000, 869.5, .047), (50000, 2044.5, .049), (157500, 7312, .059)]}
S, H, M, J = "SINGLE", "HEAD_OF_HOUSEHOLD", "SEPARATE", "JOINT"


def gain_cut(year, g): return max(0.4 * g, min(g, 1000)) if year < 2025 else min(g, 2500)


def tax(year, status, agi, off, dependents, kids, credit_agi=None):
    """State tax after the child credit, above 76,000 only, where no other credit reaches; 2023 to 2025, the years with a published credit table."""
    if agi <= 76000 or year not in KID: return None
    single, head = STD[year]; std = {S: single, M: single, H: head, J: 2 * single}[status]
    base = max(0, agi - std - off - (4000 * max(0, dependents - 1) if status in (H, J) else 0))
    start, below, rate = [b for b in (OLD if year < 2025 else NEW)[{S: "S", M: "M", H: "J", J: "J"}[status]] if base >= b[0]][-1]
    a = agi if credit_agi is None else credit_agi; row = sum(a > x for x in (25000, 50000, 75000, 100000, 200000, 350000))
    return below + rate * (base - start) - kids * KID[year][row] * (0.5 if status == M else 1)


def who(age, wages=0, gains=0, **more): return dict(age=age, employment_income=wages, long_term_capital_gains=gains, **more)


def home(kind, year, returns, pairs, law):
    assert len({r[1] is None for r in returns}) == 1 and len({r[2] is None for r in returns}) == 1, kind
    """returns: (people, status or None, adjusted gross income or None). law: (deduction, state tax) for each return, None if not worked out."""
    people = [p for r in returns for p in r[0]]; at = lambda p: next(i for i, q in enumerate(people) if q is p)
    return dict(kind=kind, year=year, people=people, units=[[at(p) for p in r[0]] for r in returns], couples=[[at(p) for p in c] for c in pairs],
                status=[r[1] for r in returns], agi=[r[2] for r in returns], law=law)


def draw(seed=20261227):
    r = random.Random(seed); out = []; amount = lambda low, high: r.randint(low // 10, high // 10) * 10; often = lambda p: r.random() < p
    years = (2019, 2023, 2024, 2025, 2026)
    def filer_income(low=77000, high=170000):
        total = amount(low, high); g = amount(0, min(total, 90000)) if often(.6) else 0; return total - g, g
    def small(limit):  # up to three times the exemption amount, often near twice it
        total = r.choice((amount(0, 3 * limit), amount(limit, 2 * limit - 10), 2 * limit, 2 * limit - .01, 2 * limit + .01, limit, limit - .01)); g = r.choice((0, total, round(total * r.random(), 2))); return round(total - g, 2), g
    for i in range(400):  # 1: the younger one files. By law the older sibling's gross income is their half of the couple's pay and all of their own property's gains
        y = years[i % 5]; L = LIMIT[y]; age = r.randint(8, 16); w, g = filer_income(); f = who(age, w, g)
        while True:
            pay, theirs, own = amount(0, 2 * L - 10), amount(0, 2 * L - 10) if often(.4) else 0, amount(0, L - 10) if often(.4) else 0
            shared = often(.5); gross = (pay + theirs + (own if shared else 0)) / 2 + (0 if shared else own)
            if gross < L and pay + own < 2 * L: break
        sib, sp = who(r.randint(max(age + 1, 14), 17), pay, own), who(r.randint(16, 30), theirs); more = [who(r.randint(0, age - 1)) for _ in range(r.choice((0, 0, 1, 2)))]
        st = (S, H)[i // 5 % 2]; off = gain_cut(y, g)
        out.append(home("1 filer of 8 to 16, older sibling with a spouse on another return", y, [([f, sib, *more], st, w + g), ([sp], M, round((pay + theirs) / 2, 2))], [[sib, sp]], [(off, tax(y, st, w + g, off, 1 + len(more), len(more))), (None, None)]))
    for i in range(250):  # 2: the older one is disabled, a qualifying child with any income, or an unrelated qualifying relative
        y = years[i % 5]; L = LIMIT[y]; age = r.randint(8, 16); w, g = filer_income(); f = who(age, w, g); dis = i // 5 % 2; st = (S, H)[i // 10 % 2] if dis else S
        a, b = (amount(0, 40000), amount(0, 60000)) if dis else (amount(0, L - 10), 0)
        old = who(r.randint(max(age, 14), 17), a, b, **({"is_permanently_and_totally_disabled": True} if dis else {"is_related_to_head_or_spouse": False})); sp = who(r.randint(16, 30)); off = gain_cut(y, g)
        out.append(home("2 the same, the older one is " + ("disabled" if dis else "unrelated"), y, [([f, old], st, w + g), ([sp], M, round((a + b) / 2, 2))], [[old, sp]], [(off, tax(y, st, w + g, off, 1, dis)), (None, None)]))
    for i in range(400):  # 3: a parent files as head of household
        y = years[i % 5]; L = LIMIT[y]; big = i // 5 % 2; w, g = filer_income() if big else small(L); p = who(r.randint(13, 17), w, g); kids = [who(r.randint(0, 3)) for _ in range(r.choice((1, 1, 2, 3)))]; sp = who(r.randint(14, 30)); total = round(w + g, 2); off = gain_cut(y, g); known = often(.75)
        group = "high income" if big else "under twice the amount" if total < 2 * L else "two to three times the amount"
        out.append(home(f"3 parent of 13 to 17, head of household, the spouse files another return, {group}", y, [([p, *kids], H, total if known else None), ([sp], M, 0 if known else None)], [[p, sp]], [(off, tax(y, H, total, off, len(kids), len(kids)) if known else None), (None, None)]))
    for i in range(450):  # 4: both spouses' separate returns
        y = years[i % 5]; L = LIMIT[y]; big = i // 5 % 3 == 0; at_young = i // 15 % 3; w, g = filer_income() if big else small(L); p = who(r.randint(13, 17), w, g); minor = often(.4)
        v, h = filer_income() if often(.7) else (amount(0, 60000), amount(0, 60000)); sp = who(r.randint(14, 17) if minor else r.randint(18, 30), v, h); kids = [who(r.randint(0, 3)) for _ in range(r.choice((1, 1, 2)))] if at_young < 2 else []
        one, two = round(w + g, 2), v + h; off = gain_cut(y, g + h) / 2; both = one + two; n = len(kids); T = lambda a: tax(y, M, a, off, 0, n, both)
        first, second = [p, *(kids if at_young == 0 else [])], [sp, *(kids if at_young == 1 else [])]
        settled = "the parent has " + ("under" if one < 2 * L else "at least") + " twice the amount" if at_young == 0 else "the child is on the other return" if at_young == 1 else "no child"
        out.append(home(f"4 separate returns, {'both under 18' if minor else 'one adult'}, {settled}", y, [(first, M, one), (second, M, two)], [[p, sp]], [(off, T(one)), (off, T(two))]))
    for i in range(200):  # 5: a married filer claims a younger sibling, a qualifying child, on a separate return
        y = years[i % 5]; L = LIMIT[y]; w, g = filer_income() if i // 5 % 2 else small(L); f = who(r.randint(15, 17), w, g); sib = who(r.randint(5, f["age"] - 1), 0, amount(0, 30000) if often(.4) else 0); sp = who(r.randint(16, 30)); total = round(w + g, 2); off = gain_cut(y, g) / 2
        out.append(home("5 filer of 15 to 17 on a separate return, a younger sibling, " + ("under" if total < 2 * L else "at least") + " twice the amount", y, [([f, sib], M, total), ([sp], M, 0)], [[f, sp]], [(off, tax(y, M, total, off, 0, 1, total)), (off, None)]))
    for i in range(150):  # 6: a joint return after the spouse's death, with a sibling whose spouse files another return
        y = years[i % 5]; L = LIMIT[y]; f = who(r.randint(15, 17), *filer_income()); w, g = f["employment_income"], f["long_term_capital_gains"]; young = often(.5); sib = who(r.randint(13, 14) if young else 17, amount(0, 2 * L - 10)); sp = who(r.randint(16, 30)); off = gain_cut(y, g)
        kid = [who(1)] if often(.5) else []; q = int(young) if f["age"] > sib["age"] else 0
        out.append(home("6 filer of 15 to 17 whose spouse died, a sibling whose spouse files another return", y, [([f, sib, *kid], J, w + g), ([sp], M, round(sib["employment_income"] / 2, 2))], [[sib, sp]], [(off, tax(y, J, w + g, off, 1 + len(kid), q + len(kid)) if young else None), (None, None)]))
    for i in range(120):  # 7: an adult entered as a dependent
        y = years[i % 5]; w, g = filer_income(); p = who(r.randint(18, 24), w, g, is_tax_unit_dependent=True); kid = who(r.randint(0, 4), is_tax_unit_dependent=True); sp = who(r.randint(18, 30), is_tax_unit_dependent=False); off = gain_cut(y, g)
        out.append(home("7 adult entered as a dependent, with a child, the spouse files another return", y, [([p, kid], H, w + g), ([sp], M, 0)], [[p, sp]], [(off, tax(y, H, w + g, off, 1, 1)), (None, None)]))
    for i in range(200):  # 8: must not move
        y = years[i % 5]; w, g = filer_income(77000, 250000); p = who(r.randint(38, 60), w, g); other = who(r.randint(35, 60)); child = who(r.randint(14, 17), 0, amount(0, 50000)); sp = who(r.randint(16, 24)); two = i // 5 % 2; off = gain_cut(y, g); st = J if two else H; k = [who(r.randint(1, 13)) for _ in range(r.choice((0, 1)))]
        out.append(home("8 adult parents of a child of 14 to 17 whose spouse files another return", y, [([p, *([other] if two else []), child, *k], st, w + g), ([sp], M, 0)], [[child, sp], *([[p, other]] if two else [])], [(off, tax(y, st, w + g, off, 1 + len(k), 1 + len(k))), (None, None)]))
    for i in range(150):  # 9: status left out, adjusted gross income left out in half of them
        y = years[i % 5]; L = LIMIT[y]; parent = i // 5 % 2; w, g = small(L) if parent else filer_income(); f = who(17 if parent else r.randint(8, 16), w, g); sp = who(r.randint(16, 30)); total = round(w + g, 2); known = i // 10 % 2
        other = who(1) if parent else who(17, 0, amount(0, 2 * L - 10)); paired = f if parent else other
        out.append(home("9 no status entered, " + ("a parent of 17 and a baby" if parent else "a younger filer and a sibling of 17") + ", a spouse on another return", y, [([f, other], None, total if known else None), ([sp], None, (0 if parent else round(other["long_term_capital_gains"] / 2, 2)) if known else None)], [[paired, sp]], [(gain_cut(y, g), None), (None, None)]))
    return out


WORKER = r"""
import json, sys
from policyengine_us import Simulation
done = []
for job in json.load(open(sys.argv[1])):
    s = {k: {} for k in ("people", "tax_units", "marital_units", "households", "families", "spm_units")}; y = job[0]["year"]
    for n, x in enumerate(job):
        names = [f"p{n}_{i}" for i in range(len(x["people"]))]
        for name, p in zip(names, x["people"]): s["people"][name] = {k: {y: v} for k, v in p.items()}
        paired = {i for c in x["couples"] for i in c}
        for g, c in enumerate(x["couples"] + [[i] for i in range(len(names)) if i not in paired]): s["marital_units"][f"m{n}_{g}"] = {"members": [names[i] for i in c]}
        for g, u in enumerate(x["units"]):
            t = {"members": [names[i] for i in u]}
            if x["status"][g] is not None: t["filing_status"] = {y: x["status"][g]}
            if x["agi"][g] is not None: t["adjusted_gross_income"] = {y: x["agi"][g]}
            s["tax_units"][f"t{n}_{g}"] = t
        s["households"][f"h{n}"] = {"members": names, "state_code": {y: "NM"}}; s["families"][f"f{n}"] = {"members": names}; s["spm_units"][f"s{n}"] = {"members": names}
    sim = Simulation(situation=s)
    done.append([[round(float(v), 4) for v in sim.calculate(k, y)] for k in ("nm_net_capital_gains_deduction", "nm_income_tax", "nm_ctc")])
json.dump(done, open(sys.argv[2], "w"))
"""


def python(t, code, *args):
    start = f"import os, sys\nsys.path[:0] = [{CORE!r}, {str(t)!r}]\nos.chdir({str(t)!r})\n"
    return subprocess.run([sys.executable, "-I", "-B", "-c", start + code, *map(str, args)], capture_output=True, text=True)


HAND = []
def by_hand(label, law, year, returns, pairs): HAND.append((label, home(label, year, returns, pairs, law)))
def parent(label, law, year, status, wages, gains, spouse, spouse_agi=0, age=16, kid=None, **more):
    p, x = who(age, wages, gains, **more), spouse; by_hand(label, law, year, [([p, kid or who(0)], status, round(wages + gains, 2)), ([x], M, spouse_agi)], [[p, x]])
def sibling(label, law, year, age, wages, pay): f, o, x = who(age, wages), who(17, pay), who(19); by_hand(label, law, year, [([f, o], S, wages), ([x], M, round(pay / 2, 2))], [[o, x]])
no = (None, None)
for w in (6399.99, 6400, 6400.01): parent(f"P1 2025, parent of 16 with a baby, head of household, {w:,.2f} of wages and 4,000 of gains, spouse of 19 on another return", [(2500, None), no], 2025, H, w, 4000, who(19))
for w in (5399.99, 5400, 5400.01): parent(f"P2 2019, the same with {w:,.2f} of wages and 3,000 of gains", [(1200, None), no], 2019, H, w, 3000, who(19))
for y in (2018, 2019): parent(f"P3 {y}, the same with 50,000 of wages and 10,000 of gains", [(None, None) if y == 2018 else (4000, 1436.85), no], y, H, 50000, 10000, who(19))
parent("P4 2025, the same with 60,000 of wages and 12,000 of gains", [(2500, 1349.625), no], 2025, H, 60000, 12000, who(19))
parent("P5 P4 with every plain entry at its default", [(2500, 1349.625), no], 2025, H, 60000, 12000, who(19), tax_unit_role_input="UNSPECIFIED", claimable_as_dependent_on_another_return=False, is_permanently_and_totally_disabled=False, is_related_to_head_or_spouse=True, social_security_retirement=0, is_blind=False)
for pay in (9399.99, 9400, 9400.01): sibling(f"S1 2023, single filer of 15, 78,000 of wages, sibling of 17 with {pay:,.2f} of wages, whose spouse of 19 files another return", [(0, 2863.85) if pay < 9400 else no, no], 2023, 15, 78000, pay)
sibling("S2 2026, single filer of 14, 78,000 of wages, sibling of 17 with 10,599.99 of wages", [(0, 2500.30), no], 2026, 14, 78000, 10599.99)
parent("R1 2025, separate returns, parent of 17 with a baby and 10,300 of gains, spouse of 22 with 90,000 of wages", [(1250, None), (1250, 3132.00)], 2025, M, 0, 10300, who(22, 90000), 90000, age=17)
parent("R2 2024, separate returns, parent of 16 with a baby and 7,000 of wages, spouse of 17 alone with 100,000 of gains", [(20000, None), (20000, 2962.10)], 2024, M, 7000, 0, who(17, 0, 100000), 100000)
parent("R3 R2, the parent has 10,099.99 of wages", [(20000, None), (20000, 2962.10)], 2024, M, 10099.99, 0, who(17, 0, 100000), 100000)
parent("R4 R2, the parent has 10,100 of wages", [(20000, None), (20000, 2962.10)], 2024, M, 10100, 0, who(17, 0, 100000), 100000)
parent("R5 R2 with every role entered", [(20000, None), (20000, 2962.10)], 2024, M, 7000, 0, who(17, 0, 100000, tax_unit_role_input="HEAD"), 100000, kid=who(0, tax_unit_role_input="DEPENDENT"), tax_unit_role_input="HEAD")
parent("R6 R2 with no wages of the parent (below the exemption amount, main's result before the repair too)", [(20000, None), (20000, 2962.10)], 2024, M, 0, 0, who(17, 0, 100000), 100000)
parent("R7 R2, the parent is 17 and the spouse 16", [(20000, None), (20000, 2962.10)], 2024, M, 7000, 0, who(16, 0, 100000), 100000, age=17)
parent("R8 R2, the spouse has 500,000 of gains", [(100000, None), (100000, 20947.10)], 2024, M, 7000, 0, who(17, 0, 500000), 500000)
parent("R9 R2 in 2025", [(1250, None), (1250, 3622.00)], 2025, M, 7000, 0, who(17, 0, 100000), 100000)
parent("R10 2024, separate returns, parent of 16 with a baby and 10,099.99 of gains, adult spouse of 20 with 100,000 of wages", [(2020, None), (2020, 3843.12)], 2024, M, 0, 10099.99, who(20, 100000), 100000)
p, c, x = who(41, 85000, 6000), who(16, 0, 9900), who(18); by_hand("N1 2024, parent of 41, 85,000 of wages, 6,000 of gains, child of 16 with 9,900 of gains, whose spouse of 18 files another return (must not move)", [(2400, 2757.30), no], 2024, [([p, c], H, 91000), ([x], M, 4950)], [[c, x]])


def tree(name, patch=None, want=None):
    t = W / name; git = lambda *a: subprocess.run(["git", "-C", str(t), *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", str(t)], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", str(t), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("c_main.txt")]).returncode: break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if patch: git("apply", "--index", str(C / patch)); have = git("write-tree"); assert have == word(want), "another tree"; say(name, "tree:", have)
    return t


def cases(t, path):
    done = python(t, f"""
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{str(path)!r}], {{'verbose': False}}))""")
    lines = (done.stdout + done.stderr).splitlines(); return next((l.strip(" =") for l in reversed(lines) if " passed" in l or " failed" in l), lines[-3:]), sorted({l[:200] for l in lines if l.startswith("FAILED")})


if __name__ == "__main__":
    trees = {"main": tree("main"), "before": tree("before", "old.patch", "old_tree.txt"), "new": tree("new", "new.patch", "new_tree.txt")}
    homes = draw(); say("homes", len(homes)); groups = {}
    for n, x in enumerate(homes): groups.setdefault((x["year"], str(sorted({k for p in x["people"] for k in p})), x["agi"][0] is None, x["status"][0] is None), []).append(n)
    (W / "jobs.json").write_text(json.dumps([*([x] for _, x in HAND), *([homes[n] for n in g] for g in groups.values())])); got = {}
    for name, t in trees.items():
        began = time.time(); done = python(t, WORKER, W / "jobs.json", W / f"{name}.json"); assert done.returncode == 0, (name, done.stderr[-2500:]); got[name] = json.loads((W / f"{name}.json").read_text()); say(name, "ran", round(time.time() - began), "s")
    say("\nBY HAND: law (deduction / state tax) for each return || deduction / state tax / child credit for each return: main ; before ; new")
    for n, (label, x) in enumerate(HAND): say(f"{label}: " + " | ".join(f"{a} / {b}" for a, b in x["law"]) + " || " + "  ;  ".join(" | ".join(f"{a:,.2f} / {b:,.2f} / {c:,.2f}" for a, b, c in zip(*got[name][n])) for name in trees))
    value = {name: {} for name in trees}
    for name in trees:
        for g, answer in zip(groups.values(), got[name][len(HAND):]):
            at = 0
            for n in g: size = len(homes[n]["units"]); value[name][n] = [v[at : at + size] for v in answer]; at += size
    tab = collections.defaultdict(collections.Counter); losers = {"before": [], "new": []}
    for n, x in enumerate(homes):
        for part, q in ((0, "D"), (1, "F")):
            use = [u for u, l in enumerate(x["law"]) if l[part] is not None]
            if not use: continue
            off = {name: [abs(value[name][n][part][u] - x["law"][u][part]) for u in use] for name in trees}; ok = {name: max(off[name]) < .02 for name in trees}
            for name in ("before", "new"):
                worse = max(a - b for a, b in zip(off[name], off["main"])); moved = any(abs(a - b) > .02 for a, b in zip(value[name][n][part], value["main"][n][part]))
                for kind in (x["kind"], "ALL"):
                    c = tab[kind]; c[q, name, ok["main"], ok[name]] += 1; c[q, name, "further"] += worse > .02; c[q, name, "moved"] += moved; c[q, name, "gap"] = max(c[q, name, "gap"], round(max(off[name]), 2))
                if worse > .02 or ok["main"] and not ok[name]: losers[name].append((round(worse, 2), x["kind"], q, x["year"], json.dumps(x["people"]), x["status"], x["agi"], x["law"], value["main"][n][part], value[name][n][part]))
            if ok["before"] and not ok["new"]:
                for kind in (x["kind"], "ALL"): tab[kind][q, "back"] += 1; tab[kind][q, "back gap"] = max(tab[kind][q, "back gap"], round(max(off["new"]), 2)); tab[kind][q, "back at main"] += value["new"][n][part] == value["main"][n][part]
    say("\nCOUNT by household, every return compared on its own. D deduction, F state tax: right in both, only now, only on main, in neither; further than main; moved; largest distance from the law")
    for kind in sorted(tab):
        c = tab[kind]; say(f"{kind} || " + " || ".join(f"{q} " + " | ".join(f"{name} " + " ".join(str(c[q, name, i, j]) for i, j in ((True, True), (False, True), (True, False), (False, False))) + f"; {c[q, name, 'further']}; {c[q, name, 'moved']}; {c[q, name, 'gap']}" for name in ("before", "new")) + f" | right before, not now {c[q, 'back']}, at main's amount {c[q, 'back at main']}, off by at most {c[q, 'back gap']}" for q in "DF"))
    for name, rows in losers.items():
        rows.sort(key=lambda z: -z[0]); say(f"\nLOSERS on {name}: {len(rows)}", dict(collections.Counter((x[1], x[2]) for x in rows)))
        for x in rows[:2] if name == "before" else rows[:60]: say(x)
    new_gains = (trees["new"] / GAINS).read_text()
    for name, t in trees.items(): (t / GAINS).write_text(new_gains); text, failed = cases(t, t / GAINS); say(f"\nThe new gains file on {name}: {text}"); [say("  ", f) for f in (failed if name != "main" else failed[:0])]
    say("OWN COUNT DONE")
