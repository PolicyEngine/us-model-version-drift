"""On a GitHub runner: made-up Minnesota families with a child born in the year, 2015 to 2020. Draws them, works out the lawful tax apart from the
model, runs main and the new commit one after the other, and prints counts and at most 200 households that end up further from the law."""
import collections, json, os, pathlib, random, subprocess, sys, time
from math import ceil

F, W = pathlib.Path(os.environ["PROBEDIR"]), pathlib.Path("/w/newborn")
Y = range(2015, 2021)
# Forms M1 and tax tables: standard deduction, exemption, brackets
SD = {"J": dict(zip(Y, (12600, 12600, 12700, 13000, 24400, 24800))), "H": dict(zip(Y, (9250, 9300, 9350, 9550, 18350, 18650)))}
EX = dict(zip(Y, (4000, 4050, 4050, 4150, 4250, 4300)))
B = {"J": dict(zip(Y, ((36650, 145620, 258260), (36820, 146270, 259420), (37110, 147450, 261510), (37850, 150380, 266700), (38770, 154020, 269010), (39410, 156570, 273470)))),
     "H": dict(zip(Y, ((30870, 124040, 206610), (31010, 124600, 207540), (31260, 125600, 209200), (31880, 128090, 213360), (32650, 131190, 214980), (33190, 133360, 218540))))}
# Working family credit: largest earnings that count, start of the reduction for couples and for others; 1, 2, 3 or more children
WF = {2015: ((11300, 18530, 18530), (27040, 31050, 31050), (21520, 25530, 25530)), 2016: ((11350, 18610, 18610), (27160, 31180, 31180), (21620, 25640, 25640)),
      2017: ((11440, 18760, 18760), (27390, 31440, 31440), (21800, 25850, 25850)), 2018: ((11670, 19130, 19130), (27930, 32060, 32060), (22230, 26360, 26360)),
      2019: ((11950, 19600, 20000), (28610, 32840, 33140), (22770, 27000, 27300)), 2020: ((12150, 19920, 20330), (29080, 33380, 33690), (23150, 27450, 27750))}
TH = {2015: 25750, 2016: 25860, 2017: 50000, 2018: 50990, 2019: 52230, 2020: 53100}


def wfc(y, s, w, k):
    if not k:
        return 0
    i = min(k, 3) - 1
    up = (.0935, .11, .11 if y < 2019 else .125)[i]
    down = ((.0602, .1082, .1082) if y < 2019 else (.06, .105, .105))[i]
    return max(0, up * min(w, WF[y][0][i]) - down * max(0, round(w - WF[y][1 if s == "J" else 2][i], 2)))


def before(y, s, w, k):
    t = max(0, w - SD[s][y] - EX[y] * (k + ((2 if s == "J" else 1) if y <= 2018 else 0)))
    x = lo = 0
    for top, r in zip(B[s][y] + (9e15,), (.0535, .0705 if y < 2019 else .068, .0785, .0985)):
        x += r * max(0, min(t, top) - lo)
        lo = top
    return x


def care(y, agi, n, e):
    if not n:
        return 0
    c = e * max(20, 35 - max(0, ceil(round((agi - 15000) / 2000, 8)))) / 100
    if y < 2017:  # the credit ends with income: $18 or $36 for each $350
        return min(c, 720 * min(n, 2) * max(0, 1 - .025 * max(0, ceil(round((agi - TH[y]) / 350, 8)))))
    return min(c, max(0, 600 * min(n, 2) - .05 * (agi - TH[y]))) if agi > TH[y] else c


def expenses(h):
    """Section 290.067, subd. 1(a) and (c), and the worksheet of Schedule M1CD. Only the couple's own newborn children bring the amount without costs."""
    ages = [k["age"] for k in h["kids"]]
    under13, own = sum(a < 13 for a in ages), sum(k["age"] < 1 and k["own"] for k in h["kids"])
    low = min(h["w1"], h["w2"]) if h["s"] == "J" else h["w1"]
    paid, most = min(h["cost"], 3000 * min(under13, 2), low), 3000 * min(own, 2)
    if h["s"] != "J" or not own or h["benefits"] or (h["cost"] >= most and low >= most):
        return paid
    return min(most, h["w1"] + h["w2"])


def law(h):
    y, s, w, ages = h["y"], h["s"], h["w1"] + h["w2"], [k["age"] for k in h["kids"]]
    return before(y, s, w, len(ages)) - wfc(y, s, w, sum(a < 19 for a in ages)) - care(y, w, sum(a < 13 for a in ages), expenses(h))


KINDS = [("own child, both parents named", 80), ("own child, one parent named", 60), ("own child, no parent ids", 60), ("own child and older children", 40), ("daughter's child", 80),
         ("grandchild, mother lives elsewhere", 80), ("own child and daughter's child", 40), ("own child, care benefits from an employer", 20), ("own child, head of household", 20), ("GAP grandchild, no parent ids", 40)]


def draw(y, kind, r):
    h = dict(y=y, s="J", kind=kind, benefits=0, cost=0, older=kind.startswith(("daughter", "grandchild", "GAP")) or "daughter" in kind)
    h["w1"] = round(r.choice((r.uniform(1000, 16000), r.uniform(16000, 45000), r.uniform(30000, 66000))), 2)
    h["w2"] = r.choice((0, 0, round(r.uniform(500, 20000), 2)))
    kid = lambda age, own, ids: dict(age=age, own=own, ids=ids)
    both, one = ("a", "b"), r.choice((("a", 0), ("b", 0), (0, "b")))
    babies = r.choice((1, 1, 1, 1, 2))
    if kind == "own child, both parents named":
        h["kids"] = [kid(0, True, both)] * babies
    elif kind == "own child, one parent named":
        h["kids"] = [kid(0, True, one)] * babies
    elif kind == "own child, no parent ids":
        h["kids"] = [kid(0, True, (0, 0))] * babies
    elif kind == "own child and older children":
        h["kids"] = [kid(0, True, both)] + [kid(a, True, both) for a in r.choice(((3,), (8,), (16,), (3, 8)))]
    elif kind == "daughter's child":
        h["kids"] = [kid(r.randint(15, 17), True, both)] + [kid(0, False, ("c0", 0))] * babies
    elif kind == "grandchild, mother lives elsewhere":
        h["kids"] = [kid(0, False, ("out", 0))] * babies
    elif kind == "own child and daughter's child":
        h["kids"] = [kid(r.randint(15, 17), True, both), kid(0, False, ("c0", 0)), kid(0, True, both)]
    elif kind == "own child, care benefits from an employer":
        h.update(kids=[kid(0, True, r.choice((both, (0, 0))))], w2=0, benefits=r.choice((1, 500, 1000, 5000)))
        if h["benefits"] > h["w1"]:  # the benefits are part of the wages
            h["benefits"] = 500
    elif kind == "own child, head of household":
        h.update(kids=[kid(0, True, ("a", 0))], w2=0, s="H")
    else:
        h["kids"] = ([kid(r.randint(15, 17), True, (0, 0))] if r.random() < .5 else []) + [kid(0, False, (0, 0))] * babies
    if not h["benefits"] and kind != "own child and daughter's child" and r.random() < .4:
        h["cost"] = r.choice((800, 2500, 3000, 4500))  # for the newborn child only
    return h


def named():
    g = lambda **x: dict(dict(y=2018, s="J", w2=0, benefits=0, cost=0, older=True), **x)
    k = lambda age, own, *ids: dict(age=age, own=own, ids=(ids + (0, 0))[:2])
    daughter = [k(17, True, "a", "b"), k(0, False, "c0")]
    return [g(kind="$10,000, daughter of 17 and her child", w1=10000, kids=daughter), g(kind="$10,000, grandchild, mother elsewhere", w1=10000, kids=[k(0, False, "out")]),
            g(kind="$45,000, grandchild, mother elsewhere", w1=45000, kids=[k(0, False, "out")]), g(kind="$45,000, daughter of 17 and her child", w1=45000, kids=daughter),
            g(kind="$45,000, grandchild, no parent ids", w1=45000, kids=[k(0, False)]), g(kind="$10,000, grandchild, no parent ids", w1=10000, kids=[k(0, False)]),
            g(kind="$15,000, two grandchildren, no parent ids", w1=15000, kids=[k(0, False), k(0, False)]),
            g(kind="$45,000, own child, both parents named", w1=45000, kids=[k(0, True, "a", "b")], older=False), g(kind="$45,000, own child, second parent named", w1=45000, kids=[k(0, True, 0, "b")], older=False),
            g(kind="$45,000, own child, benefits $1,000", w1=45000, kids=[k(0, True)], benefits=1000, older=False), g(kind="$40,000, own twins", w1=40000, kids=[k(0, True), k(0, True)], older=False),
            g(kind="$45,000, own child, no parent ids", w1=45000, kids=[k(0, True)], older=False)]


def households():
    out = {}
    for y in Y:
        r = random.Random(13184 + y)
        out[y] = [draw(y, kind, r) for kind, n in KINDS for _ in range(n)] + (named() if y == 2018 else [])
    return out


def simulate(tree):
    """Runs in its own process, with one tree on the path: one year after the other."""
    import numpy as np
    import policyengine_us
    from policyengine_us import Simulation
    assert policyengine_us.__file__.startswith(tree), policyengine_us.__file__
    result = {}
    for y, hs in households().items():
        people, units, homes, number, ids = {}, {}, {}, 0, []
        for i, h in enumerate(hs):
            who = {n: 1000 + 10 * i + j for j, n in enumerate(("a", "b", "c0", "c1", "c2", "c3"))}
            who.update({0: 0, "out": 1000 + 10 * i + 9})
            base = 45 if h["older"] else 30
            rows = [("a", base, h["w1"], (0, 0))] + ([("b", base - 1, h["w2"], (0, 0))] if h["s"] == "J" else [])
            rows += [(f"c{j}", k["age"], 0, k["ids"]) for j, k in enumerate(h["kids"])]
            members = []
            for n, age, wage, parents in rows:
                p = {"age": {y: age}, "employment_income": {y: wage}, "person_id": {y: who[n]}, "parent_1_id": {y: who[parents[0]]}, "parent_2_id": {y: who[parents[1]]}}
                if n == "a" and h["benefits"]:
                    p["dependent_care_employer_benefits"] = {y: h["benefits"]}
                people[f"p{i}{n}"] = p
                members.append(f"p{i}{n}")
                ids.append(who[n])
            units[f"t{i}"] = {"members": members, "filing_status": {y: {"J": "JOINT", "H": "HEAD_OF_HOUSEHOLD"}[h["s"]]}, **({"tax_unit_childcare_expenses": {y: h["cost"]}} if h["cost"] else {})}
            homes[f"h{i}"] = {"members": members, "state_code": {y: "MN"}}
        sim = Simulation(situation={"people": people, "tax_units": units, "households": homes})
        assert np.array_equal(sim.calculate("person_id", y), ids)
        result[y] = {v: [float(x) for x in sim.calculate(v, y)] for v in ("mn_income_tax", "mn_cdcc")}
        del sim
        print(y, len(hs), "households", flush=True)
    return result


def tally(rows):
    n = [0] * 7
    gm = gn = 0.
    for h, a, c, l in rows:
        ga, gc = abs(a - l), abs(c - l)
        n[0] += 1
        n[1 if ga <= .05 and gc <= .05 else 2 if gc <= .05 else 3 if ga <= .05 else 4] += 1
        n[5] += gc < ga - .05
        n[6] += gc > ga + .05
        gm, gn = max(gm, ga), max(gn, gc)
    return n + [round(sum(abs(a - l) for _, a, _, l in rows) / max(1, len(rows)), 2), round(gm, 2), round(gn, 2)]


def compare(main, now):
    hs = households()
    rows = [(h, main[str(y)]["mn_income_tax"][i], now[str(y)]["mn_income_tax"][i], law(h)) for y in Y for i, h in enumerate(hs[y])]
    gap = [r for r in rows if r[0]["kind"].startswith("GAP")]
    fam = [r for r in rows if r[0]["kind"].startswith("$")]
    drawn = [r for r in rows if not r[0]["kind"].startswith(("GAP", "$"))]
    print("COLUMNS households | right in both | only now | only on main | in neither | closer | further | average gap on main | largest gap on main | largest gap now")
    for y in Y:
        print("YEAR", y, tally([r for r in drawn if r[0]["y"] == y]))
    print("YEAR all", tally(drawn))
    for kind, _ in KINDS:
        print("KIND", kind, tally([r for r in rows if r[0]["kind"] == kind]))
    print("GAP by year", {y: tally([r for r in gap if r[0]["y"] == y])[5:] for y in Y})
    print("GAP largest now minus law", max(((round(r[3] - r[2], 2), r[0]["y"], r[0]["w1"], r[0]["w2"], len(r[0]["kids"])) for r in gap), default=None))
    cd = [i for y in Y for i, h in enumerate(hs[y]) if h["kind"].startswith(("daughter", "grandchild")) and not h["cost"] and now[str(y)]["mn_cdcc"][i] > 0]
    print("grandchildren with parent ids and no costs who still bring a credit now:", len(cd))
    for h, a, c, l in fam:
        print("FAMILY 2018", h["kind"], "| main %.2f | now %.2f | law %.2f" % (a, c, l))
    bad = [r for r in drawn if abs(r[2] - r[3]) > .05 or abs(r[2] - r[3]) > abs(r[1] - r[3]) + .05]
    print("not right now or further:", len(bad), "of", len(drawn))
    for h, a, c, l in bad[:200]:
        print("ROW", h["y"], h["kind"], h["w1"], h["w2"], [k["age"] for k in h["kids"]], "cost", h["cost"], "benefits", h["benefits"], "| main %.2f now %.2f law %.2f" % (a, c, l))


def main():
    core = next(p for p in sys.path if "/runtime/core-" in p)
    word = lambda n: (F / n).read_text().split()[0]
    W.mkdir(parents=True, exist_ok=True)
    trees = {n: str(W / n) for n in ("main", "now")}
    sh = lambda *a: subprocess.run(a, check=True, capture_output=True, text=True).stdout.strip()
    for name, tree in trees.items():
        sh("git", "init", "-q", tree)
        for tried in range(3):
            if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
                break
            time.sleep(20)
        sh("git", "-C", tree, "checkout", "-q", "FETCH_HEAD")
    sh("git", "-C", trees["now"], "apply", "--index", str(F / "change.patch"))
    have = sh("git", "-C", trees["now"], "write-tree")
    print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
    if have != word("tree.txt"):
        sys.exit("another tree")
    sh("git", "-C", trees["now"], "-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "state")
    print("main is", word("base"), "| now is", word("head"), flush=True)
    here = str(pathlib.Path(__file__).resolve())
    start = lambda tree: f"import os, sys, json, runpy\nsys.path[:0] = [{core!r}, {tree!r}]\nos.chdir({tree!r})\n"
    for name, tree in trees.items():
        code = start(tree) + f"m = runpy.run_path({here!r}, run_name='count')\njson.dump(m['simulate']({tree!r}), open({str(W / (name + '.json'))!r}, 'w'))"
        print("#####", name, flush=True)
        subprocess.run([sys.executable, "-I", "-B", "-c", code], check=True)
    compare(*(json.loads((W / f"{n}.json").read_text()) for n in trees))
    # The new test file on main: which of its cases fail there
    cases = "policyengine_us/tests/policy/baseline/gov/states/mn/tax/income/mn_income_tax.yaml"
    probe = pathlib.Path(trees["main"]) / "policyengine_us/tests/policy/probe.yaml"
    probe.write_text((pathlib.Path(trees["now"]) / cases).read_text())
    code = start(trees["main"]) + ("import policyengine_us\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\n"
                                   f"sys.exit(run_tests(CountryTaxBenefitSystem(), [{str(probe)!r}], {{'verbose': False}}))")
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    lines = done.stdout.splitlines()
    print("##### the new test file on main: rc", done.returncode, *sorted({x.strip() for x in lines if x.strip().startswith("Test '")}), *[x for x in lines if " passed" in x or " failed" in x], sep="\n  ", flush=True)
    code = start(trees["now"]) + ("from importlib.metadata import distributions\n"
                                  f"e = next(e for d in distributions(path=[{core!r}]) for e in d.entry_points if e.name == 'policyengine-core')\n"
                                  f"sys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {word('base')!r}]\nsys.exit(e.load()())")
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    print("##### check-formulas against main: rc", done.returncode, *(done.stdout + done.stderr).splitlines()[-40:], sep="\n  ", flush=True)


if __name__ == "__main__":
    main()
