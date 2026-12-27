"""count.py, on a GitHub runner: the comparison of the round before, the second group count again with the model itself, and new homes of the kinds in this list."""
import collections, gzip, json, os, pathlib, random, subprocess, sys, time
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
import cellsb, draw, mirror
from draw import p, fam, law, item, plausible
from families import by_hand
from kindnames import feats
from list54 import short
from names import name_of
R = random.Random(24680); may = lambda x: R.random() < x; pick = R.choice
MONEY = [30, 50, 61, 62, 80, 100, 124, 150, 190, 200, 231, 240, 241, 260, 300, 310, 364, 400]; WAGE = [80, 150, 200, 250, 270, 300, 320, 360, 420, 510, 700, 1000]
def add(H, kind, F, group, dep=None):
    if not plausible(F): return 0
    x = item(kind, F, may(.4) if dep is None else dep, True); x["group"] = group; H.append(x); return 1
def step1(H):
    a, father, second = 19 + R.randint(0, 12), may(.7), may(.25); w = pick(WAGE) if may(.9) else 0
    P = dict(parent=p(a, wages=pick(WAGE) if may(.15) else 0), student=p(19, student=True, wages=w), child=p(R.randint(0, 5), ssi=True, parents=["parent", "student"] if father else ["parent"]))
    if second: P["second"] = p(R.randint(0, 5), parents=list(P["child"]["parents"]))
    if may(.6): who = pick(["child", "child", "child", "parent"]); P[who]["support"], P[who]["support_for"] = pick(MONEY), ["child"]
    s = any(x["support"] for x in P.values()); F = fam("step 1", P, [list(P)], R.choices(["none", "marks", "ids"], [80, 10, 10])[0])
    return add(H, "1: student of 19 with wages, one return, child on SSI", F, ("nobody marked" if F["entry"] == "none" else "marked", "support" if s else "no support", "wages" if w else "no wages"))
def step2(H):
    a, n = R.randint(28, 50), pick([2, 2, 2, 3]); P = dict(parent=p(a, ssi=may(.2), wages=pick(WAGE) if may(.25) else 0))
    if may(.15): P["partner"] = p(a + R.randint(-5, 5), ssi=may(.2))
    for i in range(n): P[f"child{i}"] = p(R.randint(0, min(a - 17, 16)), ssi=may(.35), parents=["parent", "partner"] if "partner" in P else ["parent"], support=pick(MONEY) if may(.2) else 0); P[f"child{i}"]["support_for"] = [f"child{i}"]
    if may(.1): P["parent"]["support"], P["parent"]["support_for"] = pick(MONEY), ["child0"]
    F = fam("step 2", P, [list(P)], pick(["none", "none", "ids", "marks"])); old = [x for x in P if not x.startswith("child")]; F["units"] = [old, [x for x in P if x not in old]]; F["rent"] = R.choices(["child0", "parent", ""], [60, 20, 20])[0]
    k = [P[x]["ssi"] for x in P if x.startswith("child")]; return add(H, "2: children together in an SPM unit without an adult", F, ("ids" if F["entry"] == "ids" else "no ids", "no child on SSI" if not any(k) else "all on SSI" if all(k) else "some on SSI"))
def step3(H, plain):
    t = pick([16, 17, 18, 18, 18]); gap = R.randint(1, 12); other = may(.75); a = max(t + gap, 19)
    P = dict(adult=p(a), student=p(t, student=True), child=p(R.randint(0, t - 14), ssi=True, parents=["adult", "student"] if other else ["student"]))
    if may(.6): who = pick(["child", "child", "child", "student", "adult"]); P[who]["support"], P[who]["support_for"] = pick(MONEY), ["child"]
    if not plain:
        if may(.5): P["student"]["wages"] = pick(WAGE)
        if may(.25): P["adult"]["wages"] = pick(WAGE)
        if may(.12): P["adult"]["benefits"] = pick(MONEY)
        if may(.2): P["second"] = p(R.randint(0, t - 14), ssi=may(.4), parents=list(P["child"]["parents"]))
    n = list(P); F = fam("step 3", P, [n] if may(.6) else [["adult"], n[1:]], R.choices(["none", "mark:student", "ids:child"], [45, 40, 15])[0]); F["rent"] = "adult" if may(.85) else ""
    s = sum(x["support"] for x in P.values()); lo, hi = (62, 241) if F["rent"] else (40, 158)
    b = "no support" if not s else "support in the range" if lo <= s < hi else "support outside the range"
    return add(H, "3: one adult beside a student parent, " + ("no other income" if plain else "with wages, benefits or a second child"), F, (b, "student's wages" if P["student"]["wages"] else "", "adult's income" if P["adult"]["wages"] or P["adult"]["benefits"] else "", "marked" if F["entry"] != "none" else "not marked", "other parent" if other else "sister"))
def step4(H):
    a, st = R.randint(36, 50), may(.4); kid = p(19 if st else 18, student=st, march=18 if st else 17, day=pick([2, 13, 17, 30]), parents=["mother"], ssi=may(.12), support=pick(MONEY) if may(.55) else 0, wages=pick(WAGE) if st and may(.15) else 0); kid["support_for"] = ["child0"]
    P = dict(mother=p(a, wages=pick(WAGE) if may(.12) else 0, benefits=pick(MONEY) if may(.12) else 0))
    if may(.65): P["partner"] = p(R.randint(33, 55), ssi=may(.55), wages=pick(WAGE) if may(.15) else 0, benefits=pick(MONEY) if may(.15) else 0); may(.5) and kid["parents"].append("partner")
    if may(.12): P["grandmother"] = p(a + R.randint(17, 28)); P["mother"]["parents"] = ["grandmother"]
    if may(.2): P["grown"] = p(R.randint(19, 21), ssi=may(.5), parents=["mother"], support=pick(MONEY) if may(.4) else 0); P["grown"]["support_for"] = ["grown"]
    P["child0"] = kid
    if may(.1): P["child1"] = p(R.randint(0, 15), parents=["mother"], ssi=may(.4))
    n = list(P); F = fam("step 4", P, [n] if may(.4) or "partner" not in P else [[x for x in n if x != "partner"], ["partner"]], pick(["none", "none", "ids", "marks"])); F["extra"] = {"mother": {"is_pregnant": {"2026": True}, "current_pregnancy_month": {"2026-04": 9}}}
    return add(H, "4: pregnant mother, child's birthday month", F, ("somebody on SSI" if any(x["ssi"] for x in P.values()) else "nobody on SSI", F["entry"]))
def step5(H):
    P = dict(grandmother=p(R.randint(36, 56), ssi=may(.35), wages=pick(WAGE) if may(.12) else 0), mother=p(19, student=may(.8), ssi=may(.85), parents=["grandmother"]), child=p(R.randint(0, 5), ssi=may(.15), parents=["mother"]))
    who = pick(["mother", "mother", "mother", "grandmother", "child"]); mine = who != "child" and may(.35); P[who]["support"], P[who]["support_for"] = pick(MONEY), ["mother" if mine else "child"]
    F = fam("step 5", P, [["grandmother"], ["mother", "child"]] if may(.6) else [list(P)] if may(.75) else [["grandmother", "child"], ["mother"]], R.choices(["none", "mark:mother", "ids", "ids:child"], [55, 20, 15, 10])[0])
    return add(H, "5: mother of 19 on SSI beside her own mother, support", F, ("on the " + who, "her own" if mine else "the child's", "student" if P["mother"]["student"] else "not a student", "nobody marked" if F["entry"] == "none" else "marked or named", "mother on SSI" if P["mother"]["ssi"] else "mother not on SSI"))
def run(H, names, tag):
    out = {}; jobs = []
    for s in range(2): json.dump(H[s::2], gzip.open(T / f"{tag}{s}.json.gz", "wt"))
    for n in names:
        for s in range(2): jobs.append((n, s))
    live = []
    while jobs or live:
        while jobs and len(live) < 1: n, s = jobs.pop(0); live.append((n, s, subprocess.Popen([sys.executable, "-B", HERE / "worker.py", D[n], CORE, T / f"{tag}{s}.json.gz", T / f"{tag}{s}-{n}.json"], stdout=subprocess.DEVNULL)))
        n, s, q = live.pop(0); assert q.wait() == 0, (n, s); out[n, s] = json.load(open(T / f"{tag}{s}-{n}.json"))
    A = {}
    for n in names: A[n] = [0.0] * len(H); A[n][0::2], A[n][1::2] = out[n, 0], out[n, 1]
    print(f"[{time.time() - T0:.0f} s] {tag}: {len(H)} homes", flush=True); return A
def dist(x, h): v = min(abs(x - y) for y in h["hand"]); return 0 if v < .01 else v
def line(H, A, I, v="new"):
    c = collections.Counter(); worst = 0
    for i in I:
        a, x = dist(A["main"][i], H[i]), dist(A[v][i], H[i]); c["both" if a == x == 0 else "now" if x == 0 else "main" if a == 0 else "neither"] += 1; c["closer"] += x < a - .001; c["further"] += x > a + .001; worst = max(worst, x - a)
    return f"right on both {c['both']:6d} only now {c['now']:5d} only main {c['main']:4d} neither {c['neither']:5d} | closer {c['closer']:5d} further {c['further']:4d} ratio {c['closer'] / max(c['further'], 1):7.1f} largest {worst * 12:.0f}"
row = lambda H, A, i: (A["main"][i], A["old"][i] if "old" in A else "", A["new"][i], H[i]["hand"], short(H[i]["F"]), H[i]["F"]["returns"], H[i]["F"]["entry"], "units", H[i]["F"].get("units"), "rent", H[i]["F"].get("rent", "-"))
NAMED = collections.defaultdict(lambda: [0, 0])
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
further = lambda H, A, i: dist(A["new"][i], H[i]) > dist(A["main"][i], H[i]) + .001
ONLY = os.environ.get("ONLY", "")
# 1. New homes of the kinds in the list.
H = []
for make, n, extra in ((step1, 3000, ()), (step2, 2500, ()), (step3, 3000, (True,)), (step3, 5000, (False,)), (step4, 3000, ()), (step5, 3000, ())):
    k = 0
    while k < n: k += make(H, *extra)
A = run(H, ["main", "old", "new"], "kinds")
for kind in dict.fromkeys(h["set"] for h in H):
    I = [i for i, h in enumerate(H) if h["set"] == kind]; print(f"\n== {kind}: {len(I)}\n   before {line(H, A, I, 'old')}\n   now    {line(H, A, I)}")
    G = collections.defaultdict(list)
    for i in I: G[H[i]["group"]].append(i)
    for g in sorted(G, key=str): print("     ", g, len(G[g]), line(H, A, G[g])); print("        before", line(H, A, G[g], "old"))
    if kind[0] in "35":
        for m in range(4):
            G = collections.defaultdict(list)
            for i in I: G[H[i]["group"][m]].append(i)
            for g in sorted(G): print("     by", m, repr(g), len(G[g]), line(H, A, G[g])); print("        before", line(H, A, G[g], "old"))
    if kind.startswith("3"):
        P = lambda i, n: H[i]["F"]["people"].get(n, {})
        def fine(i): w, v, b, s = P(i, "student").get("wages", 0), P(i, "adult")["wages"], P(i, "adult")["benefits"], sum(x["support"] for x in H[i]["F"]["people"].values()); m = H[i]["F"]["entry"] != "none"; return ("student marked, wages " + ("0" if not w else "to 250" if w <= 250 else "270 to 320" if w <= 320 else "over 330") if m else "student not marked", "adult earns " + ("0" if not v else "to 320" if v <= 320 else "360" if v == 360 else "over 400"), "benefit" if b else "", H[i]["group"][0], "second child" if P(i, "second") else "")
        G = collections.defaultdict(list)
        for i in I: G[fine(i)].append(i)
        print("    groups with the same entries and somebody further:"); [print("      ", g, len(J), line(H, A, J)) for g, J in sorted(G.items(), key=str) if any(further(H, A, i) for i in J)]
    if kind.startswith("3"): print("    support by who has it: ", {b: line(H, A, [i for i in I if H[i]["group"][0] == b]) for b in dict.fromkeys(H[i]["group"][0] for i in I)})
    L = sorted((i for i in I if further(H, A, i)), key=lambda i: dist(A["main"][i], H[i]) - dist(A["new"][i], H[i]))
    for i in L: v = NAMED[kind[:1] + "|" + name_of(H[i]["F"])]; v[0] += 1; v[1] = max(v[1], round(12 * (dist(A["new"][i], H[i]) - dist(A["main"][i], H[i]))))
    for i in L[:9]: print("    further", name_of(H[i]["F"]), row(H, A, i))
SETS = {k: [i for i, h in enumerate(H) if h["set"].startswith(k)] for k in ("1:", "2:", "3:", "4:", "5:")}
for k, name in (("1:", "wages of a student of 19 whom nobody marks, support"), ("2:", "children together without an adult"), ("3:", "one adult beside a student parent"), ("4:", "birthday month beside a pregnancy"), ("5:", "support on a mother of 19 in school on SSI")): kept(SETS[k], A, H, line, dist, name)
kept(SETS["4:"], A, H, line, dist, "birthday month, the pregnant mother gets no SSI", lambda h: not h["F"]["people"]["mother"]["ssi"])
sys.stdout.flush()
# 2. The homes of the round before.
H = draw.draw(4000, 3000, 1500, 2500); A = run(H, ["main", "old", "new"], "before"); TAG = collections.defaultdict(collections.Counter); lost = []
def kind_of(F, dep, mu, want=None):
    """The kinds of the second group count that a home belongs to, from its entries."""
    mirror.model(F, "twins", dep, mu); why = set(mirror.WHY["last"])
    f = feats(F, dep, mu, why) if "ctx" in mirror.WHY and why else {}; P = F["people"]
    if any(k.startswith("F7") and "without" not in k for k in f): return "support on a grown sibling on SSI"
    if any(k.startswith("F2") and v[0] == ("she has no SSI", "a child on SSI") for k, v in f.items()): return "support on a mother without SSI, her child on SSI"
    if "support on a parent, grown child on SSI" in f: return "support on a parent, grown child on SSI"
    if "close" in why: return "two similar adults, one return"
    if "teen parent" in why: return "minor parent beside her own mother"
    return "+".join(sorted(x for x in why if not x.startswith("own,") and not x.startswith("g:"))) or "no kind"
for name in dict.fromkeys(h["set"] for h in H):
    I = [i for i, h in enumerate(H) if h["set"] == name]; print(f"== {name}: {len(I)}\n   before {line(H, A, I, 'old')}\n   now    {line(H, A, I)}")
    moved = [i for i in I if abs(A["old"][i] - A["new"][i]) > .01]
    if moved: print("   moved since the commit before:", len(moved), "right before", sum(dist(A["old"][i], H[i]) == 0 for i in moved), "right now", sum(dist(A["new"][i], H[i]) == 0 for i in moved), "now main's", sum(abs(A["new"][i] - A["main"][i]) < .01 for i in moved)); [print("     moved", row(H, A, i)) for i in moved[:5]]
    for i in I:
        if further(H, A, i): h = H[i]; k = kind_of(h["F"], h["dep"], h["mu"]) if not h["F"].get("units") and not h["F"].get("extra") else "-"; k = name_of(h["F"]); TAG[name][k] += 1; lost.append((round(12 * (dist(A["new"][i], h) - dist(A["main"][i], h))), k, name, row(H, A, i)))
kept(range(len(H)), A, H, line, dist, "all of the 34,794"); print("all", line(H, A, range(len(H)))); print("further, by set and kind:"); [print("  ", n, dict(c)) for n, c in TAG.items()]
big = collections.defaultdict(list); [big[x[1]].append(x[0]) for x in lost]; print("largest by kind", {k: max(v) for k, v in big.items()}); [print("   ", x) for x in sorted(lost, key=lambda x: -x[0]) if x[1] in ("other", "SSI student with wages")][:12]; print("the new homes further, by kind and name:", dict(NAMED)); sys.stdout.flush()
print(f"SUMMARY: done after {time.time() - T0:.0f} s")
