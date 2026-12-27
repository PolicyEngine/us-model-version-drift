"""count5.py, on a GitHub runner: students on SSI with wages and a benefit that can be a child's. Main, the public commit, the new commit and the lawful amounts. One process at a time."""
import collections, gzip, itertools, json, os, pathlib, random, subprocess, sys, time
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); T0 = time.time()
CORE = next(p for p in sys.path if "/runtime/core-" in p); F_ = pathlib.Path(os.environ["PROBEDIR"]); T = pathlib.Path("/w/three"); T.mkdir(exist_ok=True)
word = lambda n: (F_ / n).read_text().split()[0]
def tree(name, sha, patch=None):
    d = T / name; subprocess.run(["git", "init", "-q", d], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", d, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
    subprocess.run(["git", "-C", d, "checkout", "-q", "FETCH_HEAD"], check=True)
    if patch:
        subprocess.run(["git", "-C", d, "apply", "--index", patch], check=True); have = subprocess.run(["git", "-C", d, "write-tree"], check=True, capture_output=True, text=True).stdout.strip(); print("tree is the commit's tree:", have == word("tree.txt")); assert have == word("tree.txt")
    return d
D = {"main": tree("main", word("main.txt")), "old": tree("old", word("base")), "new": tree("new", word("base"), F_ / "change.patch")}
import draw
from draw import p, fam, law, item, plausible
from list54 import short
R = random.Random(20261227); may = lambda x: R.random() < x; pick = R.choice
BEN = [30, 50, 62, 62, 62, 100, 150, 200, 290, 310]; WAGE = [0, 150, 200, 250, 250, 300, 320, 360, 420, 500, 500, 700, 1000]; MONEY = [30, 62, 100, 150, 200, 310]
def payee_on_main(F, name="student"):
    """Whether main counts this student's wages: a mark, the head of a return with a minor, or the oldest where nobody has reached the age limit."""
    P = F["people"]; limit = lambda q: 19 if q["student"] else 18; reached = {n: q["age"] >= limit(q) for n, q in P.items()}; own = any(name in q["parents"] for q in P.values())
    marked = own and (F["entry"] == "marks" or F["entry"].startswith("ids")); unit = next(r for r in F["returns"] if name in r); head = max(unit, key=lambda n: P[n]["age"]) == name and P[name]["age"] >= 18 and any(not reached[n] for n in unit if n != name)
    if reached[name]: return marked or head
    return not any(reached.values()) and (marked or head or max(P, key=lambda n: P[n]["age"]) == name)
def one(R=R):
    t = pick([16, 17, 18, 18, 18, 19, 19, 19]); k = R.choices(["other parent", "married", "own mother", "sister", "nobody", "with a sister of 16"], [48, 14, 12, 10, 8, 8])[0]
    if k == "with a sister of 16": t = 19
    S = p(t, student=True, ssi=True, wages=pick(WAGE), benefits=pick(BEN) if may(.92) else 0); small = {}
    if k == "with a sister of 16": P = dict(student=S, child=p(pick([12, 14, 16]))); S["benefits_for"] = "child" if may(.45) and S["benefits"] else None
    else:
        par = ["other", "student"] if k in ("other parent", "married") else ["student"]; kids = {"child": p(R.randint(0, t - 14), parents=par, ssi=may(.15))}
        if may(.15): kids["second"] = p(R.randint(0, t - 14), parents=par, ssi=may(.15))
        if may(.12): c = pick(list(kids)); kids[c]["support"], kids[c]["support_for"] = pick(MONEY), [c]
        S["benefits_for"] = pick(list(kids)) if may(.45) and S["benefits"] else None
        a = {"own mother": t + R.randint(17, 30), "sister": max(19, t + R.randint(1, 11))}.get(k, max(18 if k != "married" else 18, t + R.randint(0, 20)))
        O = p(max(a, 19), wages=pick(WAGE[1:]) if may(.2) else 0, benefits=pick(MONEY) if may(.06) else 0)
        if k == "own mother": S["parents"] = ["other"]
        if k == "married": O["spouse"], S["spouse"] = "student", "other"
        P = dict(student=S, **kids) if k == "nobody" else dict(other=O, student=S, **kids)
        if t == 19 and k != "married" and may(.12): S["march"], S["day"] = 18, pick([13, 30])
    n = list(P); ret = [n] if k in ("married", "nobody") or may(.45) else [[x for x in n if x != "student"], ["student"]] if may(.5) else [["other"], [x for x in n if x != "other"]] if "other" in P else [["student"], ["child"]]
    F = fam(k, P, ret, pick(["none", "marks", "ids"])); 
    if t == 19 and k in ("other parent", "own mother", "sister") and S["march"] is None and may(.12): F["extra"] = {"student": {"is_pregnant": {"2026": True}, "current_pregnancy_month": {"2026-04": 9}}}
    return F
def grid():
    for own, ret, w, t, e, wed in itertools.product((True, False), (0, 1, 2), (0, 250, 500), (16, 17, 18, 19), ("none", "marks", "ids"), (False, True)):
        if wed and ret: continue
        P = dict(other=p(24), student=p(t, student=True, ssi=True, wages=w, benefits=62, benefits_for=None if own else "child"), child=p(1, parents=["other", "student"]))
        if wed: P["other"]["spouse"], P["student"]["spouse"] = "student", "other"
        yield fam("grid", P, [list(P)] if not ret else [["other"], ["student", "child"]] if ret == 1 else [["other", "child"], ["student"]], e)
def grown():
    """A grown parent on SSI with wages and a benefit: main counts these wages, and so does the new commit."""
    a = R.randint(24, 50); two = may(.5); P = dict(parent=p(a, ssi=True, wages=pick(WAGE[1:]), benefits=pick(BEN)))
    if two: P["other"] = p(a + R.randint(-5, 5))
    for i in range(R.choice([1, 1, 2, 3])): P[f"child{i}"] = p(R.randint(0, min(a - 18, 15)), parents=["parent", "other"] if two else ["parent"])
    P["parent"]["benefits_for"] = "child0" if may(.45) else None; return fam("grown", P, [list(P)], pick(["none", "marks", "ids"]))
H = []; GRID = list(grid())
def add(kind, F, group): x = item(kind, F, may(.4), True); x["group"] = group; H.append(x)
k = 0
while k < 5000:
    F = one()
    if not plausible(F): continue
    k += 1; S = F["people"]["student"]; add("student on SSI", F, ("main counts the wages" if payee_on_main(F) and S["wages"] else "main leaves the wages out" if S["wages"] else "no wages", F["kind"], "19" if S["age"] == 19 else "under 19", "benefit" if S["benefits"] else "no benefit"))
for F in GRID: S = F["people"]["student"]; add("grid of the example", F, ("main counts the wages" if payee_on_main(F) and S["wages"] else "main leaves the wages out" if S["wages"] else "no wages", "married" if S["spouse"] else "not married", F["entry"], f"wages {S['wages']}", "benefit is " + ("the child's" if S["benefits_for"] else "the student's")))
k = 0
while k < 1000:
    F = grown()
    if plausible(F): add("grown parent on SSI with wages and a benefit", F, (F["entry"],)); k += 1
def go(cmd): q = subprocess.Popen([sys.executable, "-B", *map(str, cmd)], stdout=subprocess.DEVNULL); assert q.wait() == 0, cmd[:2]
json.dump(H, gzip.open(T / "h.json.gz", "wt")); A = {}
for n in D: go([HERE / "worker.py", D[n], CORE, T / "h.json.gz", T / f"h-{n}.json"]); A[n] = json.load(open(T / f"h-{n}.json")); print(f"[{time.time() - T0:.0f} s] {n}: {len(H)} homes", flush=True)
def dist(x, h): v = min(abs(x - y) for y in h["hand"]); return 0 if v < .01 else v
def line(I, v="new"):
    c = collections.Counter(); worst = 0
    for i in I: a, x = dist(A["main"][i], H[i]), dist(A[v][i], H[i]); c["both" if a == x == 0 else "now" if x == 0 else "main" if a == 0 else "neither"] += 1; c["closer"] += x < a - .001; c["further"] += x > a + .001; worst = max(worst, x - a)
    return f"right on both {c['both']:5d} only now {c['now']:5d} only main {c['main']:4d} neither {c['neither']:5d} | closer {c['closer']:5d} further {c['further']:4d} ratio {c['closer'] / max(c['further'], 1):7.1f} largest {worst * 12:.0f}"
import families
families.SSI_TEEN[0] = False; other = [[float(v) for v in law(h["F"])] for h in H]; families.SSI_TEEN[0] = True; changed = [i for i, h in enumerate(H) if other[i] != h["hand"]]
row = lambda i: (A["main"][i], A["old"][i], A["new"][i], H[i]["hand"], short(H[i]["F"]), H[i]["F"]["returns"], H[i]["F"]["entry"], H[i]["group"][0], "pregnant" if H[i]["F"].get("extra") else "")
further = lambda i, v="new": dist(A[v][i], H[i]) > dist(A["main"][i], H[i]) + .001
shown = 0
def entered(F):
    """What a home's entries show, one attribute after another. No truth in it."""
    P = F["people"]; N = lambda k: "+".join(n for n in P if P[n][k]) or "nobody"; s = sum(q["support"] for q in P.values())
    return dict(entry=F["entry"], returns=len(F["returns"]), ssi=N("ssi"), people=len(P), support=("on " + N("support")) if s else "none", band="none" if not s else "to 61" if s < 62 else "62 to 240" if s < 241 else "241 and more", wages=N("wages"), benefits=N("benefits"), married="yes" if any(q["spouse"] for q in P.values()) else "no", ages="+".join(sorted({str(q["age"]) for q in P.values() if q["student"]})) or "no student", rent=F.get("rent", "-") or "none")
def kept(I, A, H, line, dist, name, want=lambda h: True):
    """The homes that get main's grant back since the public commit: what that commit did there, and the smallest ratio in a group of the same entries."""
    K = [i for i in I if want(H[i]) and abs(A["old"][i] - A["main"][i]) > .001 and abs(A["new"][i] - A["main"][i]) < .001]; G = collections.defaultdict(lambda: [0, 0, 0])
    for i in K:
        e = entered(H[i]["F"]); a, x = dist(A["main"][i], H[i]), dist(A["old"][i], H[i])
        for k in [("all", "")] + list(e.items()) + [("every entry", "|".join(map(str, e.values())))]: G[k][0] += 1; G[k][1] += x < a - .001; G[k][2] += x > a + .001
    print(f"KEPT {name}: homes {G['all', ''][0]} closer {G['all', ''][1]} further {G['all', ''][2]}")
    for fine, most in ((False, 9), (True, 2)):
        for k, v in sorted(((k, v) for k, v in G.items() if v[2] >= 3 and k[0] != "all" and (k[0] == "every entry") == fine), key=lambda y: y[1][1] / y[1][2])[:most]: print("     ", k, v, "ratio", round(v[1] / v[2], 2))
J = [i for i, h in enumerate(H) if h["set"] == "student on SSI"]
kept(J, A, H, line, dist, "students on SSI"); kept(J, A, H, line, dist, "students on SSI with a benefit, wages that main leaves out", lambda h: h["group"][0] == "main leaves the wages out" and h["group"][3] == "benefit")
for kind in dict.fromkeys(h["set"] for h in H):
    I = [i for i, h in enumerate(H) if h["set"] == kind]; print(f"\n== {kind}: {len(I)}\n   before {line(I, 'old')}\n   now    {line(I)}")
    print("   now as on main:", sum(abs(A["new"][i] - A["main"][i]) < .01 for i in I), "| largest a year from the law where main counts the wages, main and now:", [round(12 * max((dist(A[v][i], H[i]) for i in I if "counts" in H[i]["group"][0] or kind.startswith("grown")), default=0)) for v in ("main", "new")])
    for m in range(len(H[I[0]]["group"])):
        G = collections.defaultdict(list); [G[H[i]["group"][m]].append(i) for i in I]
        for g in sorted(G): print("     by", m, repr(g), len(G[g]), "\n        before", line(G[g], "old"), "\n        now   ", line(G[g]))
    L = sorted((i for i in I if further(i)), key=lambda i: dist(A["main"][i], H[i]) - dist(A["new"][i], H[i]))
    for i in L[:50]: print("    further", row(i)); shown += 1
    L = sorted((i for i in I if further(i, "old")), key=lambda i: dist(A["main"][i], H[i]) - dist(A["old"][i], H[i]))
    print("   further before:", len(L)); [print("    further before", row(i)) for i in L[:8]]; sys.stdout.flush()
print("\nIf the standard without shelter holds only for a teen parent in the group:", len(changed), "homes with another lawful amount")
for i in changed: H[i]["hand"], other[i] = other[i], H[i]["hand"]
print("   before", line(range(len(H)), "old"), "\n   now   ", line(range(len(H))), "\n   further now", sum(further(i) for i in range(len(H))))
for i in changed: H[i]["hand"], other[i] = other[i], H[i]["hand"]
# The new test cases on main, on the public commit and on the new one.
import yaml
FL = "policyengine_us/tests/policy/baseline/gov/states/fl/dcf/tanf/"; bad = 0
for f in ("fl_tca_is_in_filing_unit.yaml", "fl_tca_eligible.yaml"):
    new = yaml.safe_load(open(D["new"] / FL / f)); was = {c["name"]: c for c in yaml.safe_load(open(D["old"] / FL / f))}; names = [c["name"] for c in new if was.get(c["name"]) != c]; json.dump(names, open(T / "names.json", "w")); B = {}
    for n in D: go([HERE / "yamlcases.py", D[n], CORE, D["new"] / FL / f, T / f"y-{n}.json", T / "names.json"]); B[n] = json.load(open(T / f"y-{n}.json"))
    for c in new:
        if c["name"] in names:
            e = c["output"].get("fl_tca"); e = e if isinstance(e, list) else [e]; ok = B["new"].get(c["name"]) == [float(x) for x in e] if e != [None] else None; bad += ok is False
            print("case", "OK " if ok else "DIFFERENT", c["name"], "| expected", e, "| main", B["main"].get(c["name"]), "| before", B["old"].get(c["name"]), "" if ok else f"| new {B['new'].get(c['name'])}")
print(f"SUMMARY: done after {time.time() - T0:.0f} s, cases with another amount than expected: {bad}")
