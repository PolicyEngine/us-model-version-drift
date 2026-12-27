"""On a GitHub runner: more invented Mississippi families, one kind at a time, with the grants worked out by hand rules from the manual; main against the change. Also the households of the description. Prints counts, the largest yearly amounts and at most 200 losers."""
import json, os, pathlib, random, subprocess, sys, time
sys.path.insert(0, os.environ["PROBEDIR"] + "/draw"); sys.dont_write_bytecode = True
import draw_remote as D
from draw_remote import F, YEARS, WORK, FOLDER, SIDE, case, cents, entries, money, need, person, short, tables, unit
import named_homes

N, SEED = int(os.environ.get("DRAWN", "150")), int(os.environ.get("DRAWSEED", "27"))
OLD = ["partner", "stepfather", "pregnant daughter", "young parent", "pregnant alone"]

NAMED = '''
import json, sys
sys.path[:0] = [CORE, TREE]
from policyengine_us import Simulation
out = {}
for name, year, months, home in json.load(open(WORK + "/named.json")):
    P = home["people"]; names = list(P); s = dict(people={}, marital_units={}, tax_units={}, spm_units={}, households={})
    for n, d in P.items(): s["people"][n] = {k: v if isinstance(v, dict) else {year: v} for k, v in d.items()}
    for j, c in enumerate(home["couples"]): s["marital_units"][f"c{j}"] = {"members": c}
    for j, c in enumerate(home["taxes"]): s["tax_units"][f"t{j}"] = {"members": c}
    s["spm_units"]["u"] = {"members": names, "spm_unit_cash_assets": {year: 0}}
    s["households"]["h"] = {"members": names, "state_code": {year: "MS"}}
    sim = Simulation(situation=s)
    out[name] = [[float(sim.calculate("ms_tanf", m)[0]) for m in months], [bool(sim.calculate("ms_tanf_case_is_unsettled", m)[0]) for m in months] if HAS else []]
json.dump(out, open(WORK + "/named-" + NAME + ".json", "w"))
'''

def works(rng, p, top, zero=1):
    p["biz" if rng.random() < .25 else "wages"] = cents(rng, top, zero)
def kid(rng, role, lo, hi, p1, p2, **k):
    q = person(role, rng.randint(lo, hi), dep=True, p1=p1, p2=p2, **k); q["student"] = q["age"] >= 14; return q
def couples_of(P, pairs):
    used = {i for c in pairs for i in c}; return list(pairs) + [(i,) for i in range(len(P)) if i not in used]
def fam(kind, P, readings, pairs=(), taxes=None, **k):
    return dict(kind=kind, label=kind, P=P, couples=couples_of(P, pairs), taxes=taxes or [list(range(len(P)))], readings=readings, **k)
def with_support(kids, amounts):
    """Copies of the children with a parent's support entered on them, in cents."""
    return [dict(k, support=k["support"] + a) for k, a in zip(kids, amounts)]
def parts(total, n): return [F(total, n)] * n
def step_case(t, parent, step, kids):  # pages 263, 474-476
    return case(t, [parent], kids) if step["ssi"] else case(t, [parent], kids, max(money(step)[1] - need(t, 1), 0))

def draw(rng, kind):
    m = person("mother", rng.randint(32, 45)); P = [m]; under = lambda: [p for p in P if p["dep"] and p["age"] < 18]
    if kind == "parent on SSI":
        m["ssi"] = True; works(rng, m, 60000)
        for _ in range(rng.randint(1, 3)): P.append(kid(rng, "child", 0, 13, 0, "away"))
        return fam(kind, P, {"": lambda t: case(t, [m], P[1:])})
    if kind == "child on SSI":
        works(rng, m, 60000); P.append(kid(rng, "child", 0, 13, 0, "away", ssi=True)); works(rng, P[1], 30000, 6)
        for _ in range(rng.randint(0, 2)): P.append(kid(rng, "child", 0, 13, 0, "away"))
        return fam(kind, P, {"": lambda t: case(t, [m], P[1:])})
    if kind == "child of 18":
        works(rng, m, 60000); P.append(kid(rng, "child", 18, 18, 0, "away")); P[1]["student"] = rng.random() < .6; works(rng, P[1], 60000)
        for _ in range(rng.randint(0, 2)): P.append(kid(rng, "child", 0, 13, 0, "away"))
        return fam(kind, P, {"": lambda t: case(t, [m], P[2:])})
    if kind == "grandmother next to the parent":
        works(rng, m, 50000); m["p1"] = 1; m["p2"] = "away"; g = person("grandmother", m["age"] + 24); P.append(g)
        if rng.random() < .5: works(rng, g, 90000)
        else: g["other"] = cents(rng, 130000, 1)
        for _ in range(rng.randint(1, 2)): P.append(kid(rng, "child", 0, 13, 0, "away"))
        return fam(kind, P, {"": lambda t: case(t, [m], P[2:])}, taxes=[[0] + list(range(2, len(P))), [1]])
    if kind == "claimed child of 19 to 24":
        works(rng, m, 50000); P.append(kid(rng, "grown", 19, 24, 0, "away")); works(rng, P[1], 80000)
        for _ in range(rng.randint(1, 2)): P.append(kid(rng, "child", 0, 13, 0, "away"))
        return fam(kind, P, {"": lambda t: case(t, [m], P[2:])})
    if kind == "support paid to a parent outside the case":  # page 482
        m["ssi" if rng.random() < .5 else "undoc"] = True; works(rng, m, 40000); m["support"] = rng.randrange(1000, 60000)
        for _ in range(rng.randint(1, 2)): P.append(kid(rng, "child", 0, 13, 0, "away"))
        return fam(kind, P, {"": lambda t: case(t, [dict(m, support=0)], with_support(P[1:], parts(m["support"], len(P) - 1)))})
    if kind in ("couple with ids, one on SSI", "couple without ids, one on SSI", "two unmarried adults without ids, one on SSI"):
        h = person("husband" if "couple" in kind else "man", max(m["age"] + rng.randint(-8, 9), 24)); P.append(h); a, b = (m, h) if rng.random() < .5 else (h, m)
        a["ssi"] = True; works(rng, b, 90000); works(rng, a, 40000, 6); ids = (0, 1) if kind.startswith("couple with ids") else (None, None)
        for _ in range(rng.randint(1, 2)): P.append(kid(rng, "child", 0, 10, *ids))
        kids = P[2:]; both = lambda t: case(t, [m, h], kids)
        if ids[0] == 0: return fam(kind, P, {"": both}, [(0, 1)])
        if "couple" in kind: return fam(kind, P, {"both are the parents": both, "the parent is on SSI, the other one is a stepparent": lambda t: step_case(t, a, b, kids), "the parent isn't on SSI, the other one is a stepparent": lambda t: step_case(t, b, a, kids)}, [(0, 1)])
        return fam(kind, P, {"both are the parents": both, "only the one on SSI is": lambda t: case(t, [a], kids), "only the other one is": lambda t: case(t, [b], kids)}, taxes=[[0] + list(range(2, len(P))), [1]])
    if kind in ("couple with ids, hours entered", "couple without ids, hours entered", "couple without ids, a child of 18, no hours"):
        h = person("husband", max(m["age"] + rng.randint(-4, 9), 30)); P.append(h); works(rng, m, 60000); works(rng, h, 80000)
        for q in (m, h):
            if q["wages"] + q["biz"] and "entered" in kind: q["hours"] = rng.choice([40, 80, 99, 101, 104, 160])
        ids = (0, 1) if kind.startswith("couple with ids") else (None, None)
        for _ in range(rng.randint(1, 2)): P.append(kid(rng, "child", 0, 13, *ids))
        young = P[2:]
        if "of 18" in kind or rng.random() < .3: P.append(kid(rng, "grown", 18, 18, *ids)); works(rng, P[-1], 100000)
        pay = lambda t: case(t, [m, h], young); e = lambda q: q["wages"] + q["biz"]
        if "no hours" in kind:
            # 100 hours at the federal minimum wage of $7.25 (29 U.S.C. 206(a)(1)(C)) are $725. A business can leave less.
            full = any(q["wages"] >= 72500 or q["biz"] for q in (m, h) if e(q) == max(e(m), e(h)))
            return fam(kind, P, {"the main earner works less than 100 hours": pay, **({"the main earner works 100 hours or more": lambda t: 0} if full else {})}, [(0, 1)])
        return fam(kind, P, {"she earned more before": lambda t: 0 if m["hours"] >= 100 else pay(t), "he earned more before": lambda t: 0 if h["hours"] >= 100 else pay(t)}, [(0, 1)])
    if kind == "one parent named, another adult here":
        m["ssi"] = rng.random() < .4; works(rng, m, 50000); h = person("man", m["age"] + 2, related=False); works(rng, h, 130000); P.append(h)
        for _ in range(rng.randint(1, 2)): P.append(kid(rng, "child", 0, 13, 0, None))
        kids = P[2:]
        # No hours are entered. As the father, he counts unless the main earner works 100 hours or more.
        return fam(kind, P, {"he is the father": lambda t: case(t, [m, h], kids), "he isn't": lambda t: case(t, [m], kids)}, taxes=[[0] + list(range(2, len(P))), [1]])
    if kind == "support on a parent, one child on SSI":
        r = rng.random(); m["ssi"] = r < .3; m["undoc"] = .3 <= r < .45; works(rng, m, 40000, 2); m["support"] = rng.randrange(1000, 80000)
        P.append(kid(rng, "child", 0, 13, 0, "away", ssi=True))
        for _ in range(rng.randint(1, 2)): P.append(kid(rng, "child", 0, 13, 0, "away"))
        kids = P[1:]; free = dict(m, support=0); n = len(kids)
        return fam(kind, P, {"it is for the child on SSI": lambda t: case(t, [free], kids), "it is for one child in the case": lambda t: case(t, [free], with_support(kids, [0, m["support"]] + [0] * (n - 2))), "it is for all in equal parts": lambda t: case(t, [free], with_support(kids, parts(m["support"], n)))})
    if kind == "a grown daughter with a baby":  # page 456: two cases
        m["ssi"] = rng.random() < .4; works(rng, m, 50000, 2); P.append(kid(rng, "child", 2, 13, 0, "away")); d = person("daughter", rng.randint(19, 25), p1=0, p2="away"); works(rng, d, 60000, 2); P += [d, kid(rng, "baby", 0, 2, 2, "away", ssi=rng.random() < .15)]
        return fam(kind, P, {"": lambda t: case(t, [m], [P[1]]) + case(t, [d], [P[3]])}, taxes=[[0, 1], [2, 3]])
    if kind == "a couple with a child each":  # page 457: two cases
        h = person("husband", m["age"] + 2); P.append(h); works(rng, m, 50000, 2); works(rng, h, 70000, 2); P += [kid(rng, "hers", 0, 13, 0, "away", ssi=rng.random() < .25), kid(rng, "his", 0, 13, 1, "away", ssi=rng.random() < .25)]
        return fam(kind, P, {"": lambda t: case(t, [m], [P[2]]) + case(t, [h], [P[3]])}, [(0, 1)])
    if kind == "two children without an adult":  # page 259
        b = person("brother", rng.randint(14, 17), ssi=True); works(rng, b, 70000); P[:] = [b, kid(rng, "child", 0, 12, "away", "away")]; b["support"] = cents(rng, 40000, 4)
        return fam(kind, P, {"": lambda t: 0})
    if kind == "a mother of 16 or 17 alone with a baby":  # page 152
        m["age"] = rng.randint(16, 17); m["ssi"] = rng.random() < .6; works(rng, m, 70000); P.append(kid(rng, "baby", 0, 2, 0, "away"))
        return fam(kind, P, {"with good cause to live alone": lambda t: case(t, [m], P[1:]), "without good cause": lambda t: 0})
    if kind in ("an aunt raises children", "an aunt without a status raises children"):  # pages 255, 263
        m["role"] = "aunt"; works(rng, m, 60000); m["undoc"] = "without" in kind
        if m["undoc"]: m["support"] = cents(rng, 50000, 1)
        for i in range(rng.randint(1, 2)): P.append(kid(rng, "niece", 0, 16, "away", "away", ssi=i == 1 and rng.random() < .6))
        kids = P[1:]; out = lambda t: unit(t, [p for p in with_support(kids, parts(m["support"], len(kids))) if not p["ssi"]])
        if not any(not p["ssi"] for p in kids): out = lambda t: 0
        return fam(kind, P, {"": out} if m["undoc"] else {"she is in the case": lambda t: case(t, [m], kids), "she stays out": out})
NEW = ["parent on SSI", "child on SSI", "child of 18", "grandmother next to the parent", "claimed child of 19 to 24", "support paid to a parent outside the case", "couple with ids, one on SSI", "couple without ids, one on SSI",
       "two unmarried adults without ids, one on SSI", "couple with ids, hours entered", "couple without ids, hours entered", "couple without ids, a child of 18, no hours", "one parent named, another adult here", "support on a parent, one child on SSI",
       "a grown daughter with a baby", "a couple with a child each", "two children without an adult", "a mother of 16 or 17 alone with a baby", "an aunt raises children", "an aunt without a status raises children"]

def lawful(f, t):
    if "readings" in f: return {k: float(g(t)) for k, g in f["readings"].items()}
    v = sorted(D.law(f, t)); return {f"way {i + 1}" if len(v) > 1 else "": float(x) for i, x in enumerate(v)}

if __name__ == "__main__":
    core = next(p for p in sys.path if "/runtime/core-" in p); WORK.mkdir(parents=True, exist_ok=True)
    fams = {}
    for year in YEARS:
        rng = random.Random(SEED * 10000 + int(year)); fams[year] = []
        for k in OLD:
            for _ in range(N if k != "pregnant alone" else N // 3):
                f = D.draw(rng, k)
                if k == "partner":
                    a, b = f["P"][0], f["P"][1]; able = not a["ssi"] and not b["ssi"]; hours = (a["hours"] >= 100) + (b["hours"] >= 100)
                    work = "one can't work" if not able else ["both below 100 hours", "one 100 hours or more", "both 100 hours or more"][hours]
                    status = "no eligible common child, " if "no common" in f["label"] else ""; un = ", somebody without a status" if a["undoc"] or b["undoc"] or (not status and any(p["undoc"] for p in f["P"])) else ""
                    f["label"] = f"partner joins: {status}{work}{un}"
                if k == "stepfather" and year in ("2021", "2024"): f["label"] += ", 2021 or 2024"
                fams[year].append(f)
        fams[year] += [draw(rng, k) for k in NEW for _ in range(N)]
        json.dump([dict(people=entries(f["P"]), couples=f["couples"], taxes=f["taxes"]) for f in fams[year]], open(WORK / f"{year}.json", "w"))
    homes = named_homes.homes(); json.dump([h[:4] for h in homes], open(WORK / "named.json", "w"))
    main, before = (FOLDER / "draw/main").read_text().split()[0], (FOLDER / "draw/before").read_text().split()[0]
    res, named = {}, {}
    for side in ("before", "main", "S", "T"):
        tree = f"/w/tree-{side}"; subprocess.run(["git", "init", "-q", tree], check=True)
        for tried in range(3):
            if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", before if side == "before" else main]).returncode: break
            time.sleep(20)
        subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)
        if side in ("S", "T"):
            subprocess.run(["git", "-C", tree, "apply", "--index", str(FOLDER / f"draw/{side}.patch")], check=True)
            have = subprocess.run(["git", "-C", tree, "write-tree"], capture_output=True, text=True, check=True).stdout.strip(); want = (FOLDER / f"draw/{side}.tree").read_text().split()[0]
            print(side, "tree", have, "is the commit's:", have == want, flush=True); assert have == want
        else: print(side, before if side == "before" else main, flush=True)
        code = f"CORE, TREE, WORK, NAME, HAS, YEARS = {core!r}, {tree!r}, {str(WORK)!r}, {side!r}, {side != 'before'}, {YEARS!r}\n"
        for script in (NAMED, SIDE): subprocess.run([sys.executable, "-I", "-B", "-c", code + script], check=True)
        res[side] = json.load(open(WORK / f"{side}.json")); named[side] = json.load(open(WORK / f"named-{side}.json"))
    print("HOUSEHOLDS before | main | S | T | S open | T open | by law"); off = 0
    for h in homes:
        a, m, (b, o), (t, u) = named["before"][h[0]][0], named["main"][h[0]][0], named["S"][h[0]], named["T"][h[0]]; flag = "" if h[4] is None or [a, t] == h[4] else f"   EXPECTED {h[4]}"; off += bool(flag)
        print(f"{h[0]} | {a} | {m} | {b} | {t} | {o} | {u} | {h[5]}{flag}")
    print("households", len(homes), "not as expected", off)
    for ref, name in (("main", "S"), ("before", "S"), ("main", "T"), ("S", "T")):
        print("COMPARE", ref, name)
        table, losers = {}, []
        for year, months in YEARS.items():
            for i, f in enumerate(fams[year]):
                months_law = [lawful(f, tables(year, mo)) for mo in months]; a, b, un = res[ref][year][0][i], res[name][year][0][i], res[name][year][1][i]; times = 12 // len(months)
                for way in months_law[0]:
                    v = [x.get(way, list(x.values())[-1]) for x in months_law]
                    right = lambda x: all(abs(g - w) < .5 for g, w in zip(x, v)); dist = lambda x: abs(sum(x) - sum(v)) * times
                    row = table.setdefault((f["label"], way), dict(n=0, open=0, moved=0, both=0, only_now=0, only_main=0, neither=0, nearer=0, further=0, most_further=0, most_up=0, most_down=0, open_off=0, open_not_main=0))
                    ra, rb = right(a), right(b); move = (sum(b) - sum(a)) * times; gap = dist(b) - dist(a)
                    row["n"] += 1; row["open"] += any(un); row["moved"] += abs(move) > .5; row["both" if ra and rb else "only_now" if rb else "only_main" if ra else "neither"] += 1
                    row["nearer"] += gap < -1.5; row["further"] += gap > 1.5
                    row["most_further"] = max(row["most_further"], round(gap)); row["most_up"] = max(row["most_up"], round(move)); row["most_down"] = max(row["most_down"], round(-move))
                    row["open_not_main"] += any(u and abs(g - w) > .5 for u, g, w in zip(un, a, b))
                    if any(un): row["open_off"] = max(row["open_off"], round(dist(b)))
                    if gap > 1.5 or (ra and not rb): losers.append((round(gap), year, f["label"], way, sum(a) * times, sum(b) * times, sum(v) * times, any(un), short(f)))
        print("families", sum(map(len, fams.values())), "by year", {y: len(v) for y, v in fams.items()})
        print("label | way | " + " ".join(next(iter(table.values()))))
        total, single = {}, {}
        for k, r in sorted(table.items()):
            print(" | ".join(k), "|", *r.values(), flush=True)
            for q, x in r.items(): total[q] = max(total.get(q, 0), x) if "most" in q or q == "open_off" else total.get(q, 0) + x
        print("ALL comparisons", total); print("LOSERS", len(losers)); losers.sort(key=lambda l: -l[0]); seen = {}
        for l in losers:
            seen[l[2:4]] = seen.get(l[2:4], 0) + 1
            if seen[l[2:4]] <= (5 if ref == "main" and name == "S" else 2): print(l)
