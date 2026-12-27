"""count2.py, on a GitHub runner: three narrow kinds, one calculation at a time. A: one adult beside a student parent whose child gets SSI. B: fl_tca_is_in_filing_unit entered for everybody in a birthday month beside a pregnancy. C: the pregnant mother gets SSI herself."""
import collections, json, os, pathlib, subprocess, sys, time
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); T0 = time.time()
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(os.environ["PROBEDIR"]); T = pathlib.Path("/w/three"); T.mkdir(exist_ok=True)
word = lambda n: (F / n).read_text().split()[0]
def tree(name, sha, patch=None):
    d = T / name; subprocess.run(["git", "init", "-q", d], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", d, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
        time.sleep(15)
    subprocess.run(["git", "-C", d, "checkout", "-q", "FETCH_HEAD"], check=True)
    if patch: subprocess.run(["git", "-C", d, "apply", "--index", patch], check=True); assert subprocess.run(["git", "-C", d, "write-tree"], check=True, capture_output=True, text=True).stdout.strip() == word("tree.txt")
    return d
D = {"main": tree("main", word("main.txt")), "before": tree("before", word("base")), "now": tree("now", word("base"), F / "change.patch")}
from homes import *
from homes import R, may, pick
def run(H, names, tag):
    json.dump(H, open(T / f"{tag}.json", "w")); A = {}
    for n in names: subprocess.run([sys.executable, "-B", HERE / "worker.py", D[n], CORE, T / f"{tag}.json", T / f"{tag}-{n}.json"], check=True, stdout=subprocess.DEVNULL); A[n] = json.load(open(T / f"{tag}-{n}.json"))
    print(f"[{time.time() - T0:.0f} s] {tag}: {len(H)} homes", flush=True); return A
def dist(x, law): v = min(abs(x - y) for y in law); return 0 if v < .01 else v
def line(H, A, I, v, base="main", law="law"):
    c = collections.Counter(); w = 0
    for i in I: a, x = dist(A[base][i], H[i][law]), dist(A[v][i], H[i][law]); c["both" if a == x == 0 else "this" if x == 0 else base if a == 0 else "neither"] += 1; c["closer"] += x < a - .001; c["further"] += x > a + .001; w = max(w, x - a)
    return f"{len(I):5d} homes | right on both {c['both']:5d} only {v} {c['this']:5d} only {base} {c[base]:4d} neither {c['neither']:5d} | closer {c['closer']:5d} further {c['further']:4d} largest a month {w:.0f}"
# A
H = []
while len(H) < 3000:
    t = pick([16, 17, 18, 18]); a = max(19, t + R.randint(1, 12)); s = pick([0, 20, 45, 61, 62, 63, 100, 150, 200, 240, 241, 242, 260, 280, 293, 303, 330, 400, 500]); mate = len(H) % 2 == 0
    P = dict(adult=person(a), teen=person(t, student=True), kid0=person(R.randint(0, t - 14), ssi=True, parents=["teen", "adult"] if mate else ["teen"])); who = pick(["kid0", "kid0", "teen"])
    if s: P[who]["support"], P[who]["support_for"] = s, "kid0"
    n = list(P); h = dict(people=P, rel={} if mate else {"adult": "relative"}, returns=[n] if may(.5) else [["adult"], ["teen", "kid0"]], units=None, rent="adult", entry=pick(["none", "mark:teen", "mark:teen"]), mu=True)
    h["entry"] = "none" if h["entry"] == "none" else "marks:teen"; h["law"], h["law1"], h["group"] = lawful(h), lawful(h, False), ("no support" if not s else "1 to 61" if s < 62 else "62 to 240" if s < 241 else "241 or more", "other parent" if mate else "sister"); H.append(h)
A = run(H, D, "A")
for law, say in (("law", "sister: standard without shelter"), ("law1", "sister: full standard")):
    print("A,", say)
    for g in sorted({h["group"] for h in H}): I = [i for i, h in enumerate(H) if h["group"] == g]; print("  ", g, line(H, A, I, "now", law=law)); print("      before", line(H, A, I, "before", law=law))
I = [i for i, h in enumerate(H) if h["group"] == ("241 or more", "sister")][:6]
for i in I: print("   A main", A["main"][i], "before", A["before"][i], "now", A["now"][i], "law", H[i]["law"], "|", short(H[i]))
# B
H = []
while len(H) < 1500:
    a = R.randint(36, 50); st = may(.4); dad = may(.7); par = ["ann", "bob"] if dad else ["ann"]
    P = dict(ann=person(a, preg=True), bob=person(a + R.randint(-8, 14), ssi=may(.3)), kid0=person(19 if st else 18, student=st, turns=pick([2, 9, 17, 28]), parents=par))
    if may(.25): P["kid1"] = person(R.randint(1, 16), parents=par)
    if may(.3): P["ann"]["wages"] = pick(WAGE)
    if may(.4): P["kid0"]["support"], P["kid0"]["support_for"] = pick(MONEY), "kid0"
    n = list(P); inside = {x: not P[x]["ssi"] and (x != "bob" or dad) for x in n}
    h = dict(people=P, rel={}, returns=[n] if may(.6) else [[x for x in n if x != "bob"], ["bob"]], units=None, rent="ann", entry=pick(["none", "none", "marks", "ids"]), mu=True, inside=inside); h["law"] = lawful(h)
    h["group"] = ("ids" if h["entry"] == "ids" else "no ids", "second child under 18" if "kid1" in P else "only the child with the birthday", "two adults inside" if inside["bob"] else "one adult inside"); H.append(h)
A = run(H, ["before", "now"], "B")
print("B, entered for everybody")
for g in sorted({h["group"] for h in H}): I = [i for i, h in enumerate(H) if h["group"] == g]; print("  ", g, line(H, A, I, "now", "before"))
bad = [i for i in range(len(H)) if dist(A["now"][i], H[i]["law"]) > dist(A["before"][i], H[i]["law"]) + .001]
for i in bad[:8]: print("   B before", A["before"][i], "now", A["now"][i], "law", H[i]["law"], "|", short(H[i]))
# C
H = []
while len(H) < 1500:
    a = R.randint(36, 50); st = may(.4); dad = len(H) % 2 == 0; par = ["ann", "bob"] if dad else ["ann"]
    P = dict(ann=person(a, preg=True, ssi=True), bob=person(a + R.randint(-8, 14)), kid0=person(19 if st else 18, student=st, turns=pick([2, 9, 17, 28]), parents=par))
    if may(.25): P["kid0"]["wages"] = pick(WAGE)
    if may(.4): P["kid0"]["support"], P["kid0"]["support_for"] = pick(MONEY), "kid0"
    n = list(P); h = dict(people=P, rel={}, returns=[n] if may(.5) else [["ann", "kid0"], ["bob"]], units=None, rent="ann", entry=pick(["none", "none", "marks", "ids1"]), mu=True); h["law"] = lawful(h); h["group"] = (h["entry"], "other parent" if dad else "not a parent"); H.append(h)
A = run(H, D, "C")
print("C, the pregnant mother gets SSI")
for g in sorted({h["group"] for h in H}): I = [i for i, h in enumerate(H) if h["group"] == g]; print("  ", g, line(H, A, I, "now"))
bad = [i for i in range(len(H)) if dist(A["now"][i], H[i]["law"]) > dist(A["main"][i], H[i]["law"]) + .001]; print("  further:", len(bad), "| now main's amount in", sum(abs(A["now"][i] - A["main"][i]) < .001 for i in range(len(H))), "of", len(H))
for i in bad[:8]: print("   C main", A["main"][i], "now", A["now"][i], "law", H[i]["law"], "|", short(H[i]))
# D. A young parent and a child in two SPM units, or a home like that in which they share one.
H = []
while len(H) < 3000:
    if may(.6): h = teen()
    else:
        h = couple()
        if "bob" not in h["people"] or h["people"]["bob"]["age"] > 18 or "bob" not in h["people"]["kid0"]["parents"]: continue
    P = h["people"]; n = list(P)
    if not any(P[x]["age"] <= 18 and any(x in q["parents"] for q in P.values()) for x in n): continue
    k = 2 if len(n) < 4 or may(.8) else 3; u = [[] for _ in range(k)]; [pick(u).append(x) for x in n]; u = [x for x in u if x]
    if len(u) < 2 or not fits(h): continue
    h["units"] = u; h["rent"] = pick([*n, None]); at = {x: i for i, r in enumerate(u) for x in r}; h["law"], h["law1"] = lawful(h), lawful(h, False)
    apart = any(at[c] != at[x] for c in n for x in P[c]["parents"] if minor(P[c]) or P[c]["spouse"]); allssi = all(q["ssi"] for q in P.values())
    h["group"] = ("a child and a parent in two units" if apart else "nobody apart", "everybody on SSI" if allssi else "", "ids" if h["entry"].startswith("ids") else "no ids"); H.append(h)
A = run(H, D, "D")
print("D, a home with a parent of 16 to 18 in two or three SPM units"); I = range(len(H)); print("   all before", line(H, A, I, "before")); print("   all now   ", line(H, A, I, "now"))
for g in sorted({h["group"] for h in H}): I = [i for i, h in enumerate(H) if h["group"] == g]; print("  ", g, "\n      before", line(H, A, I, "before"), "\n      now   ", line(H, A, I, "now"), "| main's amount in", sum(abs(A["now"][i] - A["main"][i]) < .001 for i in I))
bad = [i for i in range(len(H)) if dist(A["now"][i], H[i]["law"]) > dist(A["main"][i], H[i]["law"]) + .001]; print("  further:", len(bad))
for i in bad[:40]: print("   D main", A["main"][i], "before", A["before"][i], "now", A["now"][i], "law", H[i]["law"], "|", short(H[i]))
other = [i for i in range(len(H)) if abs(A["now"][i] - A["main"][i]) > .001 and H[i]["group"][0].startswith("a child")]; print("  a child and a parent apart, and not main's amount:", len(other))
for i in other[:25]: print("   D* main", A["main"][i], "now", A["now"][i], "law", H[i]["law"], "|", short(H[i]))
# E. A pregnant mother on SSI in the birthday month beside other adults than a partner.
H = []
while len(H) < 1000:
    a = R.randint(38, 50); st = may(.4); P = dict(ann=person(a, preg=True, ssi=True)); what = pick(["old", "gran", "sis", "old+bob"]); par = ["ann"]; rel = {}
    if "bob" in what: P["bob"] = person(a + R.randint(-8, 14)); par = ["ann", "bob"] if may(.5) else par
    if "old" in what: P["old"] = person(R.randint(19, 21), parents=["ann"]); P["old"]["student"] = P["old"]["age"] == 19 and may(.6); rel["old"] = "relative"
    if what == "gran": P["gran"] = person(a + R.randint(17, 28)); P["ann"]["parents"] = ["gran"]; rel["gran"] = "relative"
    if what == "sis": P["sis"] = person(a + R.randint(-9, 9)); rel["sis"] = "relative"
    P["kid0"] = person(19 if st else 18, student=st, turns=pick([2, 9, 17, 28]), parents=list(par))
    if may(.3): P["kid0"]["support"], P["kid0"]["support_for"] = pick(MONEY), "kid0"
    for x in P:
        if x not in ("ann", "kid0") and may(.25): P[x]["wages"] = pick(WAGE)
    n = list(P); h = dict(people=P, rel=rel, returns=[n] if may(.5) else [["ann", "kid0"], [x for x in n if x not in ("ann", "kid0")]], units=None, rent="ann", entry=pick(["none", "none", "marks", "ids", "ids1"]), mu=True); h["law"] = lawful(h); h["group"] = (what, "ids" if h["entry"] == "ids" else "ids of one parent" if h["entry"] == "ids1" else "no ids"); H.append(h)
A = run(H, D, "E")
print("E, a pregnant mother on SSI beside another adult")
for g in sorted({h["group"] for h in H}): I = [i for i, h in enumerate(H) if h["group"] == g]; print("  ", g, "\n      before", line(H, A, I, "before"), "\n      now   ", line(H, A, I, "now"))
bad = [i for i in range(len(H)) if dist(A["now"][i], H[i]["law"]) > dist(A["main"][i], H[i]["law"]) + .001]; print("  further:", len(bad))
for i in bad[:20]: print("   E main", A["main"][i], "before", A["before"][i], "now", A["now"][i], "law", H[i]["law"], "|", short(H[i]))
def table(tag, title, v="now"):
    print(title); I = range(len(H)); print("   all before", line(H, A, I, "before")); print("   all now   ", line(H, A, I, "now"))
    for g in sorted({h["group"] for h in H}): I = [i for i, h in enumerate(H) if h["group"] == g]; print("  ", g, "\n      before", line(H, A, I, "before"), "\n      now   ", line(H, A, I, "now"))
    bad = sorted((i for i in range(len(H)) if dist(A["now"][i], H[i]["law"]) > dist(A["main"][i], H[i]["law"]) + .001), key=lambda i: dist(A["main"][i], H[i]["law"]) - dist(A["now"][i], H[i]["law"])); print("  further:", len(bad))
    for i in bad[:12]: print(f"   {tag} main", A["main"][i], "before", A["before"][i], "now", A["now"][i], "law", H[i]["law"], "|", short(H[i]))
# F. Two students of 18 with a child on one return, beside a grandmother or not. Half of the couples are married. Marital units are entered in half of the homes.
H = []
while len(H) < 1000:
    wed, mu, g = may(.5), may(.5), may(.6); P = {}
    if g: P["gran"] = person(R.randint(34, 52), wages=pick(WAGE) if may(.2) else 0)
    P["teen"] = person(18, student=True, parents=["gran"] if g else [], spouse="mate" if wed else None, wages=pick(WAGE) if may(.3) else 0); P["mate"] = person(18, student=True, spouse="teen" if wed else None, wages=pick(WAGE) if may(.2) else 0); P["kid0"] = person(R.randint(0, 4), ssi=may(.25), parents=["teen", "mate"])
    n = list(P); h = dict(people=P, rel={"gran": "relative"} if g else {}, returns=[["gran"], ["teen", "mate", "kid0"]] if g else [n], units=None, rent=n[0], entry=pick(["none", "marks", "ids", "ids1"]), mu=mu); h["law"] = lawful(h)
    h["group"] = ("grandmother" if g else "no grandmother", "marital units entered" if mu else "not entered", "ids" if h["entry"].startswith("ids") else "no ids"); H.append(h)
A = run(H, D, "F"); table("F", "F, two students of 18 on one return")
# G. As A, but with every kind of income of the child on SSI, and the adult on SSI in a third of the homes.
H = []
while len(H) < 3000:
    t = pick([16, 17, 18, 18]); mate = may(.5); P = dict(adult=person(max(19, t + R.randint(1, 12)), ssi=may(.33)), teen=person(t, student=True), kid0=person(R.randint(0, t - 14), ssi=True, parents=["teen", "adult"] if mate else ["teen"]))
    if may(.25): P["kid1"] = person(R.randint(0, t - 14), ssi=may(.3), parents=list(P["kid0"]["parents"]))
    s = pick([0, 30, 61, 62, 90, 100, 122, 123, 124, 150, 200, 241, 260, 303, 400])
    if s and may(.6): P["kid0"]["benefits"] = s
    elif s: who = pick(["kid0", "teen", "adult"]); P[who]["support"], P[who]["support_for"] = s, "kid0"
    if may(.25): P["teen"]["wages"] = pick(WAGE)
    if may(.2): P["adult"]["wages"] = pick(WAGE)
    n = list(P); h = dict(people=P, rel={} if mate else {"adult": "relative"}, returns=[n] if may(.5) else [["adult"], [x for x in n if x != "adult"]], units=None, rent="adult" if may(.8) else None, entry=pick(["none", "marks:teen", "marks:teen", "ids"]), mu=True); h["law"] = lawful(h)
    h["group"] = ("adult on SSI" if P["adult"]["ssi"] else "adult not on SSI", "ids" if h["entry"] == "ids" else "no ids", "other parent" if mate else "sister", "nobody has wages" if not any(q["wages"] for q in P.values()) else "wages"); H.append(h)
A = run(H, D, "G"); table("G", "G, one adult beside a student parent, every income of the child on SSI")
print(f"SUMMARY: done after {time.time() - T0:.0f} s")
