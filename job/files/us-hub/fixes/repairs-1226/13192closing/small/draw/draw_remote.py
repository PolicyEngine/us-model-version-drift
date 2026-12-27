"""On a GitHub runner: draw invented Mississippi families, work out each month's grant by hand rules from the manual, and compare main with one or more changes, one calculation at a time. Prints counts and at most 200 losers."""
import json, os, pathlib, random, subprocess, sys, time
from fractions import Fraction as F

FOLDER = pathlib.Path(os.environ["PROBEDIR"])
N = int(os.environ.get("DRAWN", "260"))
SEED = int(os.environ.get("DRAWSEED", "13192"))
WORK = pathlib.Path("/w/draw")
YEARS = {"2018": [1], "2021": list(range(1, 13)), "2023": [1], "2024": list(range(1, 13)), "2026": [1]}

SIDE = '''
import json, sys
sys.path[:0] = [CORE, TREE]
import policyengine_us
from policyengine_us import Simulation
print("package", policyengine_us.__file__, flush=True)
out = {}
for year, months in YEARS.items():
    fams = json.load(open(WORK + "/" + year + ".json"))
    got, open_ = [], []
    for start in range(0, len(fams), 700):
        s = dict(people={}, marital_units={}, tax_units={}, spm_units={}, households={})
        for h, fam in enumerate(fams[start:start + 700]):
            names = []
            for i, p in enumerate(fam["people"]):
                n = f"h{h}_{i}"; names.append(n)
                d = {k: {year: v} for k, v in p["in"].items()}
                d["receives_ssi"] = {f"{year}-{m:02d}": p["ssi"] for m in months}
                d["ssi"] = {f"{year}-{m:02d}": 500 if p["ssi"] else 0 for m in months}
                s["people"][n] = d
            for j, c in enumerate(fam["couples"]): s["marital_units"][f"h{h}_c{j}"] = {"members": [names[i] for i in c]}
            for j, c in enumerate(fam["taxes"]): s["tax_units"][f"h{h}_t{j}"] = {"members": [names[i] for i in c]}
            s["spm_units"][f"h{h}"] = {"members": names, "spm_unit_cash_assets": {year: 0}}
            s["households"][f"h{h}"] = {"members": names, "state_code": {year: "MS"}}
        sim = Simulation(situation=s)
        cols = [[float(x) for x in sim.calculate("ms_tanf", f"{year}-{m:02d}")] for m in months]
        got += [list(r) for r in zip(*cols)]
        if HAS:
            cols = [[bool(x) for x in sim.calculate("ms_tanf_case_is_unsettled", f"{year}-{m:02d}")] for m in months]
            open_ += [list(r) for r in zip(*cols)]
    out[year] = [got, open_]
    print(year, len(got), flush=True)
json.dump(out, open(WORK + "/" + NAME + ".json", "w"))
'''

def tables(year, month):
    p = f"{year}-{month:02d}"
    if p >= "2024-12": return dict(need=(339, 121), top=(200, 36, 24), old=None)
    if p >= "2021-04": return dict(need=(218, 75), top=(200, 36, 24), old=(110, 36, 24))
    return dict(need=(218, 75), top=(110, 36, 24), old=None)

def need(t, size): return t["need"][0] + (size - 1) * t["need"][1] if size > 0 else 0

def grant(t, size, gross, net):
    if size <= 0: return 0
    top = lambda x: x[0] + (x[1] if size > 1 else 0) + max(size - 2, 0) * x[2]
    if gross > int(F(185, 100) * need(t, size)) or net > need(t, size): return 0
    g = int(F(6, 10) * (need(t, size) - net))
    if t["old"] and g >= top(t["old"]): return top(t["top"])
    g = min(g, top(t["top"]))
    return g if g >= 10 else 0

def person(role, age, **k):
    d = dict(role=role, age=age, wages=0, biz=0, other=0, support=0, ssi=False, hours=0, student=False, dep=False, related=True, undoc=False, pregnant=False, p1=None, p2=None)
    d.update(k); return d

def entries(P):
    out = []
    for i, p in enumerate(P):
        ref = lambda x: 0 if x is None else 900 + i if x == "away" else x + 1
        d = dict(age=p["age"], person_id=i + 1, is_related_to_head_or_spouse=p["related"], is_tax_unit_dependent=p["dep"], parent_1_id=ref(p["p1"]), parent_2_id=ref(p["p2"]),
                 employment_income_before_lsr=p["wages"] * 12 / 100, self_employment_income_before_lsr=p["biz"] * 12 / 100, miscellaneous_income=p["other"] * 12 / 100, social_security_retirement=0,
                 child_support_received=p["support"] * 12 / 100, weekly_hours_worked=p["hours"] * 12 / 52, is_full_time_student=p["student"], is_pregnant=p["pregnant"], is_disabled=p["ssi"],
                 is_in_secondary_school=False, immigration_status="UNDOCUMENTED" if p["undoc"] else "CITIZEN")
        out.append({"in": d, "ssi": p["ssi"]})
    return out

def money(p):
    earned = 0 if p["student"] and p["age"] < 18 and p["dep"] else F(p["wages"] + p["biz"], 100)
    other = F(p["other"] + p["support"], 100)
    return earned + other, max(earned - 90, 0) + other

def part_of(p, part):
    """The part of a left-out person's income. "An assistance unit of three, with the PI disqualified (DI), will use two-thirds of the income in the budget" (page 481): the part first, then the $90."""
    earned = 0 if p["student"] and p["age"] < 18 and p["dep"] else F(p["wages"] + p["biz"], 100)
    return part * money(p)[0], max(part * earned - 90, 0) + part * F(p["other"] + p["support"], 100)

def unit(t, members, deem=0, prorated=()):
    n = len(members); part = F(n, n + len(prorated)) if prorated else 0
    gross = sum(money(p)[0] for p in members) + deem + sum(part_of(p, part)[0] for p in prorated)
    net = sum(money(p)[1] for p in members) + deem + sum(part_of(p, part)[1] for p in prorated)
    return grant(t, n, gross, net)

fine = lambda p: not p["ssi"] and not p["undoc"]
def case(t, adults, kids, deem=0):
    """A case of these parents and their children under 18. The income of an undocumented member counts in part (page 255)."""
    if not any(not k["undoc"] for k in kids): return 0  # page 192
    members = [p for p in adults + kids if fine(p)]
    return unit(t, members, deem, [p for p in adults + kids if p["undoc"]])

def law(fam, t):
    P, kind = fam["P"], fam["kind"]; by = lambda r: [p for p in P if p["role"] == r]
    m = by("mother")
    if kind == "partner":
        f, common, hers, his = by("partner"), by("common"), by("hers"), by("his")
        able = not m[0]["ssi"] and not f[0]["ssi"]
        main = (m if fam["main"] == 0 else f)[0]
        if not able or main["hours"] < 100:  # pages 192, 457, 458: a parent belongs through a child who is in the case or on SSI
            parents = [p for p, own in ((m[0], common + hers), (f[0], common + his)) if any(not k["undoc"] for k in own)]
            return {case(t, parents, common + hers + his)} if len(parents) == 2 or not (hers and his) else {case(t, m, common + hers) + case(t, f, his)}
        return {case(t, m, hers) + case(t, f, his)}
    if kind == "stepfather":
        kids, grown, s = by("hers"), by("grown"), by("stepfather")[0]
        if s["ssi"]: return {case(t, m, kids)}
        return {case(t, m, kids, max(money(s)[1] - need(t, 1 + extra), 0)) for extra in {0, len(grown)}}  # pages 263, 474-476
    if kind == "pregnant daughter": return {case(t, m, by("hers"))}  # pages 152, 192
    if kind == "young parent":
        f, d, baby, kids = by("partner"), by("daughter"), by("baby"), by("common")
        able = not m[0]["ssi"] and not f[0]["ssi"]
        main = (m if fam["main"] == 0 else f)[0]
        if not able or main["hours"] < 100: return {case(t, m + f, d + kids + baby)}
        trial = m + f + kids  # pages 457, 458, 473: the parents' income above their own needs and those of their other children
        return {case(t, d, baby, max(sum(money(p)[1] for p in m + f) - need(t, len(trial)), 0))}
    if kind == "pregnant alone": return {0}

def cents(rng, top, zero=2): return rng.choice([0] * zero + [rng.randrange(1, top // 1000) * 1000, rng.randrange(1, top)])

def draw(rng, kind):
    P, couples = [], []
    e = lambda p: p["wages"] + p["biz"]
    def works(p, top, zero=2):
        p["biz" if rng.random() < .3 else "wages"] = cents(rng, top, zero)
        if e(p): p["hours"] = rng.choice([40, 80, 99, 101, 104, 160])
    def child(role, lo, hi, p1, p2, ssi=.15, undoc=0.0):
        k = person(role, rng.randint(lo, hi), dep=True, p1=p1, p2=p2, ssi=rng.random() < ssi)
        k["undoc"] = not k["ssi"] and rng.random() < undoc
        if k["age"] >= 14: k["student"] = rng.random() < .8; k["wages"] = cents(rng, 70000, 1) if rng.random() < .6 else 0
        if not k["undoc"] and rng.random() < .12: k["support"] = cents(rng, 40000)
        P.append(k)
    m = person("mother", rng.randint(38, 48)); P.append(m)
    if kind == "partner":
        works(m, 60000); m["ssi"] = rng.random() < .15; m["undoc"] = not m["ssi"] and rng.random() < .1
        f = person("partner", rng.randint(38, 50), related=False); works(f, 160000, 1); f["ssi"] = rng.random() < .1; f["undoc"] = not f["ssi"] and rng.random() < .1
        if rng.random() < .15: f["other"] = cents(rng, 90000)
        P.append(f)
        for _ in range(rng.randint(1, 2)): child("common", 0, 13, 0, 1, undoc=.6)
        more = rng.random()
        if more < .75:
            for _ in range(rng.randint(1, 2)): child("hers", 2, 17, 0, "away")
        elif more < .9: child("his", 2, 17, 1, "away")
        taxes = [[i for i, p in enumerate(P) if p["role"] not in ("partner", "his")], [i for i, p in enumerate(P) if p["role"] in ("partner", "his")]]
    elif kind == "stepfather":
        m["ssi"] = rng.random() < .55
        if not m["ssi"] or rng.random() < .3: works(m, 40000)
        s = person("stepfather", rng.randint(30, 52)); works(s, 100000, 1); s["ssi"] = rng.random() < .04; P.append(s); couples.append((0, 1))
        for _ in range(rng.choice([1, 1, 2, 3, 4, 5])): child("hers", 1, 17, 0, "away")
        if rng.random() < .15: P.append(person("grown", rng.randint(18, 20), dep=True, p1=0, p2="away", wages=cents(rng, 60000)))
        taxes = [list(range(len(P)))]
    elif kind == "pregnant daughter":
        m["ssi"] = rng.random() < .3; works(m, 30000, 4)
        P.append(person("daughter", rng.randint(18, 25), pregnant=True, p1=0, p2=rng.choice([None, "away"]))); works(P[-1], 90000, 1); P[-1]["ssi"] = rng.random() < .05
        for _ in range(rng.choice([1, 1, 2])): child("hers", 1, 15, 0, rng.choice(["away", "away", None]) if False else "away", ssi=.35)
        if rng.random() < .3: P.append(person("brother", rng.randint(18, 24), p1=0, p2="away")); works(P[-1], 60000, 3)
        if rng.random() < .3:
            P.append(person("grandmother", 63)); works(P[-1], 60000, 3); m["p1"] = len(P) - 1; m["p2"] = "away"
        taxes = [[i for i, p in enumerate(P) if p["role"] in ("mother", "hers")]] + [[i] for i, p in enumerate(P) if p["role"] not in ("mother", "hers")]
    elif kind == "young parent":
        works(m, 60000, 1); f = person("partner", rng.randint(38, 50), related=False); works(f, 90000, 1); f["ssi"] = rng.random() < .05; P.append(f)
        if rng.random() < .4:
            for q in (m, f): q["hours"] = rng.choice([101, 104, 160]); q["wages"] = q["wages"] or rng.randrange(1000, 60000)
        P.append(person("daughter", rng.choice([16, 17]), dep=True, p1=0, p2=1, student=rng.random() < .5)); works(P[-1], 40000, 4); P[-1]["ssi"] = rng.random() < .05
        P.append(person("baby", rng.randint(0, 1), dep=True, p1=2, p2="away", ssi=rng.random() < .1))
        if rng.random() < .35: child("common", 3, 13, 0, 1)
        taxes = [[i for i in range(len(P)) if i != 1], [1]]
    else:
        m["pregnant"] = True; m["age"] = rng.randint(18, 40); works(m, 30000); taxes = [[0]]
        if rng.random() < .4: P.append(person("husband", rng.randint(20, 45))); works(P[-1], 30000); couples.append((0, 1)); taxes = [[0, 1]]
        if rng.random() < .3: P.append(person("child", rng.randint(0, 5), dep=True, p1=0, p2="away", undoc=True)); taxes[0].append(len(P) - 1)
    fam = dict(kind=kind, P=P, taxes=taxes, main=0)
    if kind in ("partner", "young parent"): fam["main"] = 0 if e(P[0]) > e(P[1]) else 1 if e(P[1]) > e(P[0]) else rng.randint(0, 1)
    if kind in ("partner", "young parent") and rng.random() < .3: fam["main"] = rng.randint(0, 1)
    used = {i for c in couples for i in c}
    fam["couples"] = couples + [(i,) for i in range(len(P)) if i not in used]
    label = kind
    if kind == "partner":
        und = [p for p in P if p["role"] == "common" and p["undoc"]]; com = [p for p in P if p["role"] == "common"]
        label += ", no common child with a status" if len(und) == len(com) else ", some common child with a status"
    if kind == "stepfather" and any(p["student"] and p["age"] < 18 and p["wages"] for p in P[2:]): label += ", working student"
    if kind == "pregnant daughter":
        ssi = any(p["ssi"] for p in P if p["role"] in ("mother", "hers")); left = any(p["role"] in ("grandmother", "brother") for p in P)
        label += ", somebody on SSI" if ssi else ", no SSI, another adult" if left else ", nobody leaves"
    if kind == "young parent":
        a, b = P[0]["hours"] >= 100, P[1]["hours"] >= 100
        label += ", both 100 hours" if a and b else ", one 100 hours" if a or b else ", both less"
    fam["label"] = label
    return fam

def short(fam):
    r = []
    for p in fam["P"]:
        b = [f"{p['role']} {p['age']}"]
        b += [f"{k} {p[k] / 100:.2f}" for k in ("wages", "biz", "other", "support") if p[k]] + ([f"{p['hours']}h"] if p["hours"] else [])
        b += [k for k in ("ssi", "student", "undoc", "pregnant") if p[k]]
        r.append(" ".join(b))
    return "; ".join(r)

if __name__ == "__main__":
    core = next(p for p in sys.path if "/runtime/core-" in p)
    WORK.mkdir(parents=True, exist_ok=True)
    kinds = ["partner", "stepfather", "pregnant daughter", "young parent", "pregnant alone"]
    fams = {}
    for year in YEARS:
        rng = random.Random(SEED * 10000 + int(year)); size = lambda k: N if k != "pregnant alone" else N // 5
        fams[year] = [draw(rng, k) for k in kinds for _ in range(size(k))]
        json.dump([dict(people=entries(f["P"]), couples=f["couples"], taxes=f["taxes"]) for f in fams[year]], open(WORK / f"{year}.json", "w"))
    main = (FOLDER / "draw/main").read_text().split()[0]
    names = (FOLDER / "draw/names").read_text().split()
    res = {}
    for name in ["main", *names]:
        tree = f"/w/tree-{name}"
        subprocess.run(["git", "init", "-q", tree], check=True)
        for tried in range(3):
            if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", main]).returncode: break
            time.sleep(20)
        subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)
        if name != "main":
            subprocess.run(["git", "-C", tree, "apply", "--index", str(FOLDER / f"draw/{name}.patch")], check=True)
            have = subprocess.run(["git", "-C", tree, "write-tree"], capture_output=True, text=True, check=True).stdout.strip()
            want = (FOLDER / f"draw/{name}.tree").read_text().split()[0]
            print(name, "tree", have, "is the commit's:", have == want, flush=True); assert have == want
        code = f"CORE, TREE, WORK, NAME, HAS, YEARS = {core!r}, {tree!r}, {str(WORK)!r}, {name!r}, {name != 'main'}, {YEARS!r}\n" + SIDE
        subprocess.run([sys.executable, "-I", "-B", "-c", code], check=True)
        res[name] = json.load(open(WORK / f"{name}.json"))
    print("families", sum(len(v) for v in fams.values()), "by year", {y: len(v) for y, v in fams.items()})
    for name in names:
        table, losers = {}, []
        for year, months in YEARS.items():
            for i, fam in enumerate(fams[year]):
                lawful = [sorted(law(fam, tables(year, m))) for m in months]
                a, b = res["main"][year][0][i], res[name][year][0][i]; un = res[name][year][1][i]
                right = lambda x: all(any(abs(g - v) < .5 for v in vs) for g, vs in zip(x, lawful))
                ways = max(len(v) for v in lawful); sums = [sum(v[min(w, len(v) - 1)] for v in lawful) for w in range(ways)]
                far = lambda x, s: abs(sum(x) - s)
                times = 12 // len(months)
                gap = min(far(b, s) - far(a, s) for s in sums) * times
                month_gap = max(min(abs(g - v) - abs(h - v) for v in vs) for g, h, vs in zip(b, a, lawful))
                row = table.setdefault((fam["label"]), dict(n=0, open=0, moved=0, both=0, only_now=0, only_main=0, neither=0, further_year=0, further_month=0, most=0))
                ra, rb = right(a), right(b)
                row["n"] += 1; row["open"] += any(un); row["moved"] += any(abs(g - h) > .5 for g, h in zip(a, b))
                row["both" if ra and rb else "only_now" if rb else "only_main" if ra else "neither"] += 1
                row["further_year"] += gap > 1.5; row["further_month"] += month_gap > .5; row["most"] = max(row["most"], round(gap))
                if gap > 1.5 or month_gap > .5 or (ra and not rb): losers.append((round(gap), year, fam["label"], sum(a) * times, sum(b) * times, [s * times for s in sums], any(un), short(fam)))
        print("#####", name)
        total = {}
        for k, r in sorted(table.items()):
            print(k, r, flush=True)
            for q, v in r.items(): total[q] = max(total.get(q, 0), v) if q == "most" else total.get(q, 0) + v
        print("ALL", total); print("LOSERS", len(losers))
        losers.sort(key=lambda l: -l[0]); seen = {}
        for l in losers:
            seen[l[2]] = seen.get(l[2], 0) + 1
            if seen[l[2]] <= int(os.environ.get("SHOWN", "9")): print(l)
        wrong = {}
        for year in YEARS:
            for i, fam in enumerate(fams[year]):
                b = res[name][year][0][i]; v = law(fam, tables(year, YEARS[year][0]))
                if not any(abs(b[0] - x) < .5 for x in v) and not res[name][year][1][i][0]:
                    wrong.setdefault(fam["label"], []).append((year, res["main"][year][0][i][0], b[0], sorted(v), short(fam)))
        print("SETTLED AND NOT AS BY HAND, first month"); [print(k, len(v), *v[:2], sep="\n   ") for k, v in sorted(wrong.items())]
