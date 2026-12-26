"""own.py, on a GitHub runner: the reader's own homes with the model on main and on the new commit, and one kind of the plain count split further."""
import collections, json, os, pathlib, random, subprocess, sys
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(os.environ["PROBEDIR"]); T = pathlib.Path("/w/three"); T.mkdir(exist_ok=True)
word = lambda n: (F / n).read_text().split()[0]
def tree(name, patch=None):
    d = T / name; subprocess.run(["git", "init", "-q", d], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", d, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    subprocess.run(["git", "-C", d, "checkout", "-q", "FETCH_HEAD"], check=True)
    if patch:
        subprocess.run(["git", "-C", d, "apply", "--index", patch], check=True); have = subprocess.run(["git", "-C", d, "write-tree"], check=True, capture_output=True, text=True).stdout.strip(); print("tree is the commit's tree:", have == word("tree.txt")); assert have == word("tree.txt")
    return d
STD = {0: 0, 1: 180, 2: 241, 3: 303, 4: 364, 5: 426, 6: 487}
R = random.Random(777); may = lambda x: R.random() < x; pick = R.choice
MONEY = [50, 80, 100, 150, 200, 250, 300, 310, 400]; WAGE = [150, 250, 300, 420, 510, 700, 1000]
Y = lambda v: {"2026": v}
def pay(n, wages, other):
    """n people, the wages that count by worker, other income."""
    if not n: return 0.0
    s = STD[n]; after = [max(w - 90, 0) for w in wages]
    if sum(after) + other < s: after = [max(a - 110, 0) / 2 for a in after]
    left = s - sum(after) - other; left = float(int(left + 1e-9)) if left > 0 else 0.0
    return left if left >= 10 else 0.0
def person(age, rent=False, student=False, ssi=False, wages=0, support=0):
    e = dict(age=Y(age))
    if rent: e["pre_subsidy_rent"] = Y(9600)
    if student: e.update(is_in_secondary_school=Y(True), is_full_time_student=Y(True))
    if ssi: e["ssi"] = {"2026-04": 400}
    if wages: e["employment_income_before_lsr"] = Y(wages * 12)
    if support: e["child_support_received"] = Y(support * 12)
    return e
homes = []
def add(kind, group, people, law, tax=None, spm=None): homes.append(dict(kind=kind, group=group, people=people, law=law, tax=tax or [list(people)], spm=spm or [list(people)]))
for _ in range(2000):  # children together in an SPM unit without an adult
    a, n = R.randint(28, 50), pick([2, 2, 2, 3]); pssi, w = may(.2), pick(WAGE) if may(.25) else 0
    kids = [dict(age=R.randint(0, min(a - 17, 16)), ssi=may(.35), support=pick(MONEY) if may(.2) else 0) for _ in range(n)]
    ids = may(.4); P = dict(parent=person(a, ssi=pssi, wages=w), **{f"child{i}": person(rent=i == 0, **k) for i, k in enumerate(kids)})
    if ids:
        for i, k in enumerate(P): P[k]["person_id"] = Y(i + 1); i and P[k].update(parent_1_id=Y(1))
    stay = [k for k in kids if not k["ssi"]]
    law = pay(len(stay) + (not pssi), [] if pssi else [w], sum(k["support"] for k in stay))
    s = sum(k["ssi"] for k in kids); add("children together in an SPM unit, parent in another", ("ids" if ids else "no ids", "no child on SSI" if not s else "all on SSI" if s == n else "some on SSI"), P, law, spm=[["parent"], [k for k in P if k != "parent"]])
for _ in range(4000):  # two unmarked adults less than 13 years apart on one return, the younger a student of 19 with wages
    a, father = 19 + R.randint(0, 12), may(.7); w, sup, second = pick(WAGE), pick(MONEY) if may(.6) else 0, may(.25)
    P = dict(parent=person(a, rent=True), student=person(19, student=True, wages=w), child=person(R.randint(0, 5), ssi=True, support=sup))
    if second: P["second"] = person(R.randint(0, 5))
    law = pay(1 + father + second, [w] if father else [], 0)
    add("student of 19 with wages, unmarked, one return, child on SSI", ("support" if sup else "no support", "wages " + ("over $330" if w > 330 else "under")), P, law); homes[-1]["true"] = "both parents" if father else "partner isn't a parent"
for _ in range(4000):  # the only adult beside a marked or unmarked student parent
    t = pick([16, 17, 18, 18, 18]); gap = R.randint(1, 12); other = may(.75); sup = pick(MONEY) if may(.6) else 0; mark = may(.5)
    P = dict(adult=person(t + gap if t + gap > 18 else 19, rent=True), student=person(t, student=True), child=person(R.randint(0, t - 14), ssi=True, support=sup))
    if mark: P["student"]["own_children_in_household"] = Y(1)
    add("one adult beside a student parent, child on SSI", ("marked" if mark else "not marked", "no support" if not sup else "support up to $62" if sup < 62 else "support $62 to $240" if sup < 241 else "support over $240"), P, pay(1 + other, [], 0)); homes[-1]["true"] = "other parent" if other else "sister or brother"
path = T / "own.json"; json.dump(homes, open(path, "w")); D = {"main": tree("main"), "new": tree("new", F / "change.patch")}
P_ = [subprocess.Popen([sys.executable, "-B", HERE / "own_worker.py", D[n], CORE, path, T / f"{n}.json"]) for n in D]; assert not any(p.wait() for p in P_)
A = {n: json.load(open(T / f"{n}.json")) for n in D}
def table(I):
    c = collections.Counter(); worst = 0
    for i in I:
        a, x = abs(A["main"][i] - homes[i]["law"]), abs(A["new"][i] - homes[i]["law"]); a = 0 if a < .01 else a; x = 0 if x < .01 else x
        c["right on both" if a == x == 0 else "only now" if x == 0 else "only main" if a == 0 else "neither"] += 1; c["nearer"] += x < a; c["further"] += x > a; worst = max(worst, x - a)
    return dict(c), "largest a year", round(worst * 12)
for kind in dict.fromkeys(h["kind"] for h in homes):
    I = [i for i, h in enumerate(homes) if h["kind"] == kind]; print(f"\n== {kind}: {len(I)}", *table(I))
    for key in (lambda h: h["group"], lambda h: (h["group"], h.get("true"))):
        for g in sorted({key(homes[i]) for i in I}, key=str): print("   ", g, *table([i for i in I if key(homes[i]) == g]))
    bad = sorted(((abs(A["new"][i] - homes[i]["law"]) - abs(A["main"][i] - homes[i]["law"]), i) for i in I), reverse=True)[:6]
    for d, i in bad:
        if d > .01: print("    e.g. main", A["main"][i], "new", A["new"][i], "law", homes[i]["law"], json.dumps(homes[i]["people"])[:420])
sys.stdout.flush()
# The builder's own draws (the 960,000 homes of the second count), kind "two unmarked adults, one return", split by a student of 19 with wages.
import cellsb, mirror
from families import by_hand
from list54 import short
Q = random.Random(99); C = collections.defaultdict(collections.Counter); ex = []
for seed in range(16):
    for G, dep, mu in cellsb.gen(5000 + seed, 60000):
        P = G["people"]
        for n, p in P.items():
            kids = [c for c in P if n in P[c]["parents"] and P[c]["age"] < 18]
            if p["benefits"] and not p["benefits_for"] and kids and Q.random() < .4: p["benefits_for"] = Q.choice(kids)
        w = mirror.model(G, "twins", dep, mu); why = set(mirror.WHY["last"])
        if why & mirror.RULES or "close" not in why: continue
        X = mirror.WHY["ctx"]; N = list(P); ad = [n for n in N if not X["minor"][n] and (X["in_unit"][n] or X["ssi"][n])]
        if any(P[n]["benefits"] and not X["ssi"][n] for n in ad) or any((P[n]["wages"] or P[n]["benefits"]) and X["ssi"][n] for n in N): continue  # main's result now
        hand = by_hand(G); a = mirror.model(G, "main", dep, mu); d = lambda x: min(abs(x - y) for y in hand); r = "nearer" if d(w) < d(a) else "further" if d(w) > d(a) else "same"
        s = any(X["s19"][n] and P[n]["wages"] and not X["payee"][n] for n in ad); k = ("student of 19 whose wages are left out" if s else "nobody such", "support" if any(P[n]["support"] for n in N) else "no support", "child on SSI" if any(X["ssi"][c] for c in N if X["minor"][c]) else "adult on SSI")
        C[k][r] += 1; C[k]["right on main, wrong now"] += d(a) == 0 < d(w)
        if r == "further" and s and len(ex) < 14: ex.append((a, w, hand, short(G), G["returns"], G["entry"], dep, mu))
print("\n== the second count's homes, two unmarked adults on one return, wages or support only")
for k, c in sorted(C.items()): print("   ", k, dict(c))
for e in ex: print("    further:", e)
print("SUMMARY: done")
