"""On a GitHub runner: draw invented Mississippi families, work out the grant by hand rules, and compare two commits of policyengine-us."""
import json, os, pathlib, random, subprocess, sys, time
from fractions import Fraction as F

HEAD, MAIN = "97122f181666a63fdf7545ab1844fbeacd484d3e", "1e575048df518cccbf4827d6f86fe88c93771a2a"
PERIODS = ["2026-01", "2023-01", "2018-01"]
N = int(os.environ.get("DRAWN", "1400"))
WORK = pathlib.Path("/w/draw"); 

SIDE = '''
import json, sys
sys.path[:0] = [CORE, TREE]
import policyengine_us
from policyengine_us import Simulation
print("package", policyengine_us.__file__, flush=True)
out = {}
for period in PERIODS:
    fams = json.load(open(WORK + "/" + period + ".json"))
    got, open_ = [], []
    for start in range(0, len(fams), 700):
        part = fams[start:start+700]
        s = dict(people={}, marital_units={}, tax_units={}, spm_units={}, households={})
        y = period[:4]
        for h, fam in enumerate(part):
            names = []
            for i, p in enumerate(fam["people"]):
                n = f"h{h}_{i}"; names.append(n)
                d = {k: {y: v} for k, v in p["in"].items()}
                d["receives_ssi"] = {period: p["ssi"]}
                d["ssi"] = {period: 500 if p["ssi"] else 0}
                s["people"][n] = d
            for j, c in enumerate(fam["couples"]): s["marital_units"][f"h{h}_c{j}"] = {"members": [names[i] for i in c]}
            for j, c in enumerate(fam["taxes"]): s["tax_units"][f"h{h}_t{j}"] = {"members": [names[i] for i in c]}
            s["spm_units"][f"h{h}"] = {"members": names, "spm_unit_cash_assets": {y: 0}}
            s["households"][f"h{h}"] = {"members": names, "state_code": {y: "MS"}}
        sim = Simulation(situation=s)
        got += [float(x) for x in sim.calculate("ms_tanf", period)]
        if HAS: open_ += [bool(x) for x in sim.calculate("ms_tanf_case_is_unsettled", period)]
    out[period] = [got, open_]
    print(period, len(got), flush=True)
named = {}
for name, year, months, fam in json.load(open(WORK + "/named.json")):
    s = dict(people={}, marital_units={}, tax_units={}, spm_units={}, households={})
    names = []
    for i, p in enumerate(fam["people"]):
        n = f"p{i}"; names.append(n)
        d = {k: {year: v} for k, v in p["in"].items()}
        d["receives_ssi"] = {f"{year}-{m:02d}": p["ssi"] for m in range(1, 13)}
        d["ssi"] = {f"{year}-{m:02d}": 500 if p["ssi"] else 0 for m in range(1, 13)}
        s["people"][n] = d
    for j, c in enumerate(fam["couples"]): s["marital_units"][f"c{j}"] = {"members": [names[i] for i in c]}
    for j, c in enumerate(fam["taxes"]): s["tax_units"][f"t{j}"] = {"members": [names[i] for i in c]}
    s["spm_units"]["u"] = {"members": names, "spm_unit_cash_assets": {year: 0}}
    s["households"]["h"] = {"members": names, "state_code": {year: "MS"}}
    sim = Simulation(situation=s)
    named[name] = [float(sim.calculate("ms_tanf", m)[0]) for m in months]
out["named"] = named
json.dump(out, open(WORK + "/" + NAME + ".json", "w"))
'''

def tables(period):
    if period >= "2024-12": return dict(need=(339, 121), top=(200, 36, 24), old=None)
    if period >= "2021-04": return dict(need=(218, 75), top=(200, 36, 24), old=(110, 36, 24))
    return dict(need=(218, 75), top=(110, 36, 24), old=None)

def grant(t, size, gross, net):
    if size <= 0: return 0
    need = t["need"][0] + (size - 1) * t["need"][1]
    top = lambda x: x[0] + (x[1] if size > 1 else 0) + max(size - 2, 0) * x[2]
    if gross > int(F(185, 100) * need) or net > need: return 0
    g = int(F(6, 10) * (need - net))
    if t["old"] and g >= top(t["old"]): return top(t["top"])
    g = min(g, top(t["top"]))
    return g if g >= 10 else 0

def person(age, wages=0, biz=0, ss=0, support=0, ssi=False, hours=0, student=False, child=False, related=True, undoc=False, pregnant=False, p1=0, p2=0, pid=0):
    return dict(age=age, wages=wages, biz=biz, ss=ss, support=support, ssi=ssi, hours=hours, student=student, child=child, related=related, undoc=undoc, pregnant=pregnant, p1=p1, p2=p2, pid=pid)

def entries(p):
    d = dict(age=p["age"], person_id=p["pid"], is_related_to_head_or_spouse=p["related"], is_tax_unit_dependent=p["child"], parent_1_id=p["p1"], parent_2_id=p["p2"],
             employment_income_before_lsr=p["wages"] * 12 / 100, self_employment_income_before_lsr=p["biz"] * 12 / 100, social_security_retirement=0, miscellaneous_income=p["ss"] * 12 / 100,
             child_support_received=p["support"] * 12 / 100, weekly_hours_worked=p["hours"] * 12 / 52, is_full_time_student=p["student"], is_pregnant=p["pregnant"], is_disabled=p["ssi"],
             immigration_status="UNDOCUMENTED" if p["undoc"] else "CITIZEN")
    d["is_in_secondary_school"] = p["age"] == 18 and p["student"]
    return dict(**{"in": d}, ssi=p["ssi"])

def money(p, t):
    earned = 0 if (p["student"] and p["age"] < 18 and p["child"]) else F(p["wages"] + p["biz"], 100)
    other = F(p["ss"] + p["support"], 100)
    return earned + other, max(earned - 90, 0) + other

def unit_grant(t, members, deem=0):
    gross = sum(money(p, t)[0] for p in members) + deem; net = sum(money(p, t)[1] for p in members) + deem
    return grant(t, len(members), gross, net)

def in_case(p): return not p["ssi"] and not p["undoc"]

def law(fam, t):
    """All grants that the manual allows for the facts drawn (more than one if a fact isn't drawn)."""
    P, kind = fam["P"], fam["kind"]
    kids = [p for p in P if p["child"] and p["age"] < 18]
    if kind in ("mother", "grandmother", "stepfather"):
        mother = P[0]
        qualifying = [k for k in kids if not k["undoc"]]
        if not qualifying: return {0}
        unit = ([mother] if in_case(mother) else []) + [k for k in kids if in_case(k)]
        if kind != "stepfather": return {unit_grant(t, unit)}
        step = P[1]
        if step["ssi"]: return {unit_grant(t, unit)}
        res = set()
        grown = sum(1 for p in P[2:] if p["age"] >= 18)
        for extra in {0, grown, sum(1 for p in P[2:] if p not in unit)}:
            need = t["need"][0] + extra * t["need"][1]
            res.add(unit_grant(t, unit, max(money(step, t)[1] - need, 0)))
        return res
    if kind in ("father", "couple"):
        mother, father = P[0], P[1]
        common = [k for k in kids if k["whose"] == "both"]; hers = [k for k in kids if k["whose"] == "hers"]; his = [k for k in kids if k["whose"] == "his"]
        able = not mother["ssi"] and not father["ssi"]
        e = lambda p: p["wages"] + p["biz"]
        res = set()
        mains = [mother] if e(mother) > e(father) else [father] if e(father) > e(mother) else [mother, father]
        if fam["anyhistory"]: mains = [mother, father]
        for main in mains:
            deprived = not able or main["hours"] < 100
            if common and deprived:
                if not any(not k["undoc"] for k in kids): res.add(0); continue
                parents = [p for p, own in ((mother, common + hers), (father, common + his)) if any(not k["undoc"] for k in own)]
                res.add(unit_grant(t, [p for p in parents if in_case(p)] + [k for k in kids if in_case(k)]))
            else:
                total = 0
                for parent, own in ((mother, hers), (father, his)):
                    if any(not k["undoc"] for k in own): total += unit_grant(t, ([parent] if in_case(parent) else []) + [k for k in own if in_case(k)])
                res.add(total)
        return res
    if kind == "pregnant": return {0}

def cents(rng, top): return rng.choice([0, 0, rng.randrange(1, 100) * 100 * (top // 10000), rng.randrange(1, top)])

def draw(rng):
    kind = rng.choice(["mother", "grandmother", "stepfather", "stepfather", "father", "father", "couple", "pregnant"])
    m = person(rng.randint(30, 45), pid=1)
    def wages(p, top=90000):
        if rng.random() < .7: p["wages"] = cents(rng, top)
        else: p["biz"] = cents(rng, top)
        if e(p): p["hours"] = rng.choice([40, 80, 99, 101, 120, 160])
    e = lambda p: p["wages"] + p["biz"]
    P, couples, taxes = [m], [], None
    n = 1
    def kid(age, p1, p2, whose="hers"):
        nonlocal n
        k = person(age, child=True, p1=p1, p2=p2, pid=100 + len(P)); k["whose"] = whose
        if age >= 14: k["student"] = rng.random() < .8; k["wages"] = cents(rng, 70000) if rng.random() < .4 else 0
        if age < 18:
            k["ssi"] = rng.random() < .15; k["undoc"] = rng.random() < .07 and not k["ssi"]
            if rng.random() < .15 and not k["ssi"]: k["support"] = cents(rng, 40000)
        P.append(k)
    if kind == "pregnant":
        m["pregnant"] = True; m["age"] = rng.randint(19, 40); wages(m, 30000)
        if rng.random() < .4: h = person(rng.randint(20, 45), pid=2); wages(h, 30000); P.append(h); couples.append((0, 1))
        if rng.random() < .3 and m["age"] > 36: kid(18, 1, 99)
        if rng.random() < .4: kid(rng.randint(0, 5), 1, 99); P[-1].update(undoc=True, ssi=False, support=0)
    else:
        wages(m, 60000); m["ssi"] = rng.random() < (.5 if kind == "stepfather" else .2)
        if kind == "stepfather":
            s = person(rng.randint(30, 50), pid=2); wages(s, 90000); s["ssi"] = rng.random() < .05; P.append(s); couples.append((0, 1))
        if kind in ("father", "couple"):
            s = person(rng.randint(30, 50), pid=2, related=kind == "couple"); wages(s, 90000); s["ssi"] = rng.random() < .15; P.append(s)
            if kind == "couple": couples.append((0, 1))
            for _ in range(rng.randint(1, 2)): kid(rng.randint(0, 13), 1, 2, "both")
            if kind == "father" and rng.random() < .3: kid(rng.randint(2, 17), 1, 99)
            elif kind == "father" and rng.random() < .3: kid(rng.randint(2, 17), 2, 98, "his")
        else:
            for _ in range(rng.randint(1, 3)): kid(rng.randint(1, 17), 1, 99)
        if kind != "father" and rng.random() < .3: kid(rng.choice([18, 18, 19]), 1, 2 if kind == "couple" else 99)
        if kind == "grandmother":
            g = person(m["age"] + 25, pid=3); wages(g); g["ss"] = cents(rng, 60000); g["ssi"] = rng.random() < .1 and not g["ss"]; P.append(g)
    fam = dict(kind=kind, P=P, couples=couples, anyhistory=False)
    used = {i for c in couples for i in c}
    fam["couples"] = couples + [(i,) for i in range(len(P)) if i not in used]
    if kind == "father": fam["taxes"] = [[0] + [i for i, p in enumerate(P) if p["child"] and p.get("whose") != "his"], [1] + [i for i, p in enumerate(P) if p.get("whose") == "his"]]
    elif kind == "grandmother": g = len(P) - 1; fam["taxes"] = [[i for i in range(len(P)) if i != g], [g]]
    else: fam["taxes"] = [list(range(len(P)))]
    return fam

def short(fam):
    r = []
    for p in fam["P"]:
        b = [f"{p['age']}"]
        for k in ("wages", "biz", "ss", "support"):
            if p[k]: b.append(f"{k} {p[k]/100:.2f}")
        if p["hours"]: b.append(f"{p['hours']}h")
        for k in ("ssi", "student", "undoc", "pregnant"):
            if p[k]: b.append(k)
        if p.get("whose"): b.append(p["whose"])
        r.append(" ".join(b))
    return fam["kind"] + ": " + "; ".join(r)

if __name__ == "__main__":
    core = next(p for p in sys.path if "/runtime/core-" in p)
    WORK.mkdir(parents=True, exist_ok=True)
    fams = {}
    for period in PERIODS:
        rng = random.Random(1227 + int(period[:4])); fams[period] = [draw(rng) for _ in range(N)]
        json.dump([dict(people=[entries(p) for p in f["P"]], couples=f["couples"], taxes=f["taxes"]) for f in fams[period]], open(WORK / f"{period}.json", "w"))
    named = []
    def add(name, year, months, P, couples, taxes=None, extra=None):
        for i, p in enumerate(P): p["pid"] = p["pid"] or i + 1
        used = {i for c in couples for i in c}
        E = [entries(p) for p in P]
        for i, more in (extra or {}).items(): E[i]["in"].update(more)
        named.append((name, year, months, dict(people=E, couples=list(couples) + [(i,) for i in range(len(P)) if i not in used], taxes=taxes or [list(range(len(P)))])))
    teen = lambda w, age=16, **k: person(age, wages=w, student=True, child=True, p1=1, p2=99, **k)
    step = lambda w, kid, **k: [person(35, ssi=True), person(37, wages=w), kid]
    for y, ms in (("2021", ["2021-03", "2021-04"]), ("2024", ["2024-11", "2024-12"]), ("2017", ["2017-01"]), ("2015", ["2015-01"])):
        add(f"mother on SSI, child 6 {ms}", y, ms, [person(30, ssi=True), person(6, child=True)], ())
        add(f"mother on SSI, stepfather 250, student 16 with 700 {ms}", y, ms, step(25000, teen(70000)), ((0, 1),))
        add(f"mother on SSI, stepfather 250, student 16 without wages {ms}", y, ms, step(25000, teen(0)), ((0, 1),))
        add(f"pregnant woman alone {ms}", y, ms, [person(25, pregnant=True)], ())
    add("child turns 18 in June [06, 07]", "2026", ["2026-06", "2026-07"], [person(40), person(18, child=True)], (), extra={1: {"social_security_birth_month": 6}})
    for w in (20000, 27600, 30000, 36000, 43100, 50000, 57000, 65300):
        for tw in (0, 9000, 20000, 30000, 40000, 50000, 70000):
            add(f"mother on SSI, stepfather {w/100:.0f}, student 16 with {tw/100:.0f}", "2026", ["2026-01"], step(w, teen(tw)), ((0, 1),))
    for tw in (0, 30000, 70000):
        add(f"mother no income, stepfather 561, her child of 18, student 16 with {tw/100:.0f}", "2026", ["2026-01"], [person(35), person(37, wages=56100), person(18, child=True, p1=1, p2=99), teen(tw)], ((0, 1),))
        add(f"mother on SSI, stepfather 431, her child of 18, student 16 with {tw/100:.0f}", "2026", ["2026-01"], [person(37, ssi=True), person(37, wages=43100), person(18, child=True, p1=1, p2=99), teen(tw)], ((0, 1),))
        add(f"mother on SSI, husband 431, student 16 with {tw/100:.0f}, no ids", "2026", ["2026-01"], [person(37, ssi=True), person(37, wages=43100), person(16, wages=tw, student=True, child=True)], ((0, 1),))
    json.dump(named, open(WORK / "named.json", "w"))
    res = {}
    for name, sha in (("main", MAIN), ("head", HEAD)):
        tree = f"/w/tree-{name}"
        subprocess.run(["git", "init", "-q", tree], check=True)
        for tried in range(3):
            if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
            time.sleep(20)
        subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)
        print(name, subprocess.run(["git", "-C", tree, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), flush=True)
        code = f"CORE, TREE, WORK, NAME, HAS, PERIODS = {core!r}, {tree!r}, {str(WORK)!r}, {name!r}, {name == 'head'}, {PERIODS!r}\n" + SIDE
        subprocess.run([sys.executable, "-I", "-B", "-c", code], check=True)
        res[name] = json.load(open(WORK / f"{name}.json"))
    print("NAMED: main, now")
    for k in res["main"]["named"]: print(k, "|", res["main"]["named"][k], res["head"]["named"][k])
    losers, table = [], {}
    for period in PERIODS:
        t = tables(period)
        for i, fam in enumerate(fams[period]):
            lawful = law(fam, t); a, b, un = res["main"][period][0][i], res["head"][period][0][i], res["head"][period][1][i]
            hit = lambda x: any(abs(x - v) < .5 for v in lawful)
            row = table.setdefault((period, fam["kind"]), dict(n=0, both=0, only_now=0, only_main=0, neither=0, further=0, moved=0, open=0))
            row["n"] += 1; row["open"] += un; row["moved"] += abs(a - b) > .5
            ra, rb = hit(a), hit(b)
            row["both" if ra and rb else "only_now" if rb else "only_main" if ra else "neither"] += 1
            worse = min(abs(b - v) - abs(a - v) for v in lawful) > 1 if len(lawful) else False
            if worse: row["further"] += 1
            if worse or (ra and not rb): losers.append((period, a, b, sorted(lawful), un, short(fam)))
    for k, r in sorted(table.items()): print(k, r, flush=True)
    print("LOSERS", len(losers))
    for l in losers[:150]: print(l)
    print("NEITHER, settled, sample")
    shown = 0
    for period in PERIODS:
        t = tables(period)
        for i, fam in enumerate(fams[period]):
            b, un = res["head"][period][0][i], res["head"][period][1][i]; lawful = law(fam, t)
            if not un and not any(abs(b - v) < .5 for v in lawful) and shown < 45:
                shown += 1; print((period, res["main"][period][0][i], b, sorted(lawful), short(fam)))
