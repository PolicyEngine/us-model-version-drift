"""mine.py, on a GitHub runner: hand-made homes and new draws on main, on the commit before and on the new one. Prints counts and at most 200 homes."""
import collections, json, os, pathlib, random, subprocess, sys, time
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); T0 = time.time()
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(os.environ["PROBEDIR"]); T = pathlib.Path("/w/three"); T.mkdir(exist_ok=True)
word = lambda n: (F / n).read_text().split()[0]
def tree(name, sha, patch=None, want=None):
    d = T / name; subprocess.run(["git", "init", "-q", d], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", d, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
        time.sleep(15)
    subprocess.run(["git", "-C", d, "checkout", "-q", "FETCH_HEAD"], check=True)
    if patch:
        subprocess.run(["git", "-C", d, "apply", "--index", patch], check=True); ok = subprocess.run(["git", "-C", d, "write-tree"], check=True, capture_output=True, text=True).stdout.strip() == word(want); print(name, "is the commit's tree:", ok); assert ok
    return d
D = {"main": tree("main", word("main.txt")), "prev": tree("prev", word("base"), F / "prev.patch", "prevtree.txt"), "now": tree("now", word("base"), F / "change.patch", "tree.txt")}
import yaml
C = {}
for n in D: subprocess.run([sys.executable, "-B", HERE / "cases.py", D[n], CORE, T / f"c-{n}.json", str(F / "probe.yaml"), str(F / "probe2.json")], check=True, stdout=subprocess.DEVNULL); C[n] = json.load(open(T / f"c-{n}.json"))
for f in ("probe.yaml", "probe2.json"):
    for c in yaml.safe_load(open(F / f)):
        print("HOME", c["name"], "\n   written", [float(x) for x in c["output"]["fl_tca"]], *[f"\n   {n:7s} {C[n][c['name']]}" for n in D], "\n   as written:", C["now"][c["name"]] == [float(x) for x in c["output"]["fl_tca"]], flush=True)
import homes
from homes import *
from homes import may, pick, R
R.seed(4111227)
def run(H, tag):
    json.dump(H, open(T / f"{tag}.json", "w")); A = {}
    for n in D: subprocess.run([sys.executable, "-B", HERE / "worker2.py", D[n], CORE, T / f"{tag}.json", T / f"{tag}-{n}.json"], check=True, stdout=subprocess.DEVNULL); A[n] = json.load(open(T / f"{tag}-{n}.json"))
    print(f"[{time.time() - T0:.0f} s] {tag}: {len(H)} homes", flush=True); return A
def dist(x, law): v = min(abs(x - y) for y in law); return 0 if v < .01 else v
def line(H, A, I, v, base="main", law="law"):
    c = collections.Counter(); w = 0
    for i in I: a, x = dist(A[base][i], H[i][law]), dist(A[v][i], H[i][law]); c["both" if a == x == 0 else "this" if x == 0 else base if a == 0 else "neither"] += 1; c["closer"] += x < a - .001; c["further"] += x > a + .001; w = max(w, x - a)
    return f"{len(I):5d} homes | both {c['both']:5d} only {v} {c['this']:5d} only {base} {c[base]:4d} neither {c['neither']:5d} | closer {c['closer']:5d} further {c['further']:4d} largest a year {w * 12:.0f}"
def table(H, A, tag, title, show=14):
    I = range(len(H)); print(title); print("   all prev", line(H, A, I, "prev")); print("   all now ", line(H, A, I, "now"), "| main's amount in", sum(abs(A["now"][i] - A["main"][i]) < .001 for i in I))
    for g in sorted({h["group"] for h in H}): I = [i for i, h in enumerate(H) if h["group"] == g]; print("  ", g, "\n      prev", line(H, A, I, "prev"), "\n      now ", line(H, A, I, "now"))
    bad = sorted((i for i in range(len(H)) if dist(A["now"][i], H[i]["law"]) > dist(A["main"][i], H[i]["law"]) + .001), key=lambda i: dist(A["main"][i], H[i]["law"]) - dist(A["now"][i], H[i]["law"])); print("   further:", len(bad))
    for i in bad[:show]: print(f"   {tag} main", A["main"][i], "prev", A["prev"][i], "now", A["now"][i], "law", H[i]["law"], "|", short(H[i]), H[i].get("dep", ""), flush=True)
# Q. The earlier check's kinds of homes with a new seed.
Q = homes.draw(.4)
for h in Q: h["group"] = h["kind"]
A = run(Q, "Q"); table(Q, A, "Q", "Q, a new draw of the earlier check's homes", 40)
# S. One adult beside a student parent whose child gets SSI. Every income, rent of 0, 50 and 800.
H = []
while len(H) < 2500:
    t = pick([16, 17, 18, 18]); mate = may(.5); a = max(19, t + R.randint(1, 15)); P = dict(adult=person(a, ssi=may(.25)), teen=person(t, student=may(.92)), kid0=person(R.randint(0, t - 14), ssi=True, parents=["teen", "adult"] if mate else ["teen"]))
    if may(.3): P["kid1"] = person(R.randint(0, t - 14), ssi=may(.3), parents=list(P["kid0"]["parents"]))
    s = pick([0, 30, 39, 41, 60, 61, 62, 63, 90, 122, 123, 124, 160, 200, 241, 260, 303, 400]); how = pick(["benefit", "kid", "teen", "adult"])
    if s and how == "benefit": P["kid0"]["benefits"] = s
    elif s: P[{"kid": "kid0"}.get(how, how)].update(support=s, support_for="kid0")
    if may(.2): P["teen"]["wages"] = pick(WAGE)
    if may(.2): P["adult"]["wages"] = pick(WAGE)
    if may(.08): P["adult"]["benefits"] = pick(MONEY)
    n = list(P); h = dict(people=P, rel={} if mate else {"adult": "relative"}, returns=[n] if may(.5) else [["adult"], [x for x in n if x != "adult"]], units=None, rent="adult" if may(.8) else None, entry=pick(["none", "marks:teen", "marks:teen", "ids", "ids1"]), mu=True); h["law"] = lawful(h)
    h["group"] = ("ids" if h["entry"] == "ids" else "no full ids", "13 or more years older" if a - t >= 13 else "young parent out of school" if not P["teen"]["student"] else "can be a sister", "parent" if mate else "sister"); H.append(h)
A = run(H, "S"); table(H, A, "S", "S, one adult beside a student parent, child on SSI")
# M. A pregnant mother, on SSI or not, in the month of a child's birthday, with all kinds of others.
H = []
while len(H) < 1500:
    h = homes.birthday(); P = h["people"]
    if not P["ann"]["preg"]: continue
    if may(.5): P["ann"]["ssi"] = True
    h["law"] = lawful(h); h["group"] = ("mother on SSI" if P["ann"]["ssi"] else "mother not on SSI", "ids" if h["entry"] == "ids" else "no full ids", "second child" if "kid1" in P else "only child"); H.append(h)
A = run(H, "M"); table(H, A, "M", "M, a pregnant mother in the month of a child's birthday")
# E. The group is entered as the law has it, for everybody, in that month: size and grant follow the entry.
H = []
while len(H) < 1000:
    h = homes.birthday(); P = h["people"]
    if any(q["support"] or q["benefits"] for q in P.values()): continue
    some = any(minor(q) for q in P.values()); h["inside"] = {n: not q["ssi"] and (n == "ann" or (n.startswith("kid") and minor(q)) or (n == "bob" and some and "bob" in P["kid0"]["parents"])) for n, q in P.items()}; h["law"] = lawful(h)
    h["group"] = ("pregnant" if P["ann"]["preg"] else "not pregnant", "child counts" if minor(P["kid0"]) else "born on the first", "second child" if "kid1" in P else "only child"); H.append(h)
D2 = dict(D); D = {k: v for k, v in D2.items() if k != "main"}; A = run(H, "E"); D = D2; A["main"] = A["prev"]; table(H, A, "E", "E, entered for everybody as the law has it (main has no such entry: prev stands there)")
# Z. Two or three SPM units with a young parent, and a second family, a lodger or an uncle in the home.
H = []
while len(H) < 1500:
    h = homes.teen(); P = h["people"]; more = pick(["lodger", "family", "nothing", "nothing"])
    if more == "lodger": P["lodger"] = person(R.randint(19, 60), ssi=may(.2), wages=pick(WAGE) if may(.3) else 0)
    if more == "family": P["ann"] = person(R.randint(30, 48), ssi=may(.3), wages=pick(WAGE) if may(.2) else 0); P["sib"] = person(R.randint(1, 17), ssi=may(.2), parents=["ann"])
    n = list(P); add = [x for x in n if x in ("lodger", "ann", "sib")]; own = [x for x in n if x not in add]; u = [own] if may(.45) else [[x for x in own if x != y] for y in [pick(own)]] + [[y]]
    h["units"] = [x for x in [*u, add] if x]; h["returns"] = [r for r in [*h["returns"], add] if r]; h["rent"] = pick([own[0], add[0] if add else own[-1], None])
    if len(h["units"]) < 2 or not homes.fits(h): continue
    at = {x: i for i, r in enumerate(h["units"]) for x in r}; apart = any(at[c] != at[x] for c in P for x in P[c]["parents"] if homes.minor(P[c]))
    h["law"] = lawful(h); h["group"] = (more, "a child and a parent apart" if apart else "nobody apart", "ids" if h["entry"].startswith("ids") else "no ids"); H.append(h)
A = run(H, "Z"); table(H, A, "Z", "Z, homes with a parent of 16 to 18 in two or three SPM units"); o = [i for i in range(len(H)) if abs(A["now"][i] - A["main"][i]) > .001]; print("   not main's amount:", len(o), collections.Counter((H[i]["group"][:2], "all on SSI" if all(q["ssi"] for q in H[i]["people"].values()) else "") for i in o))
# F. Two students of 18 with a child on one return, no marital units entered.
H = []
while len(H) < 1500:
    wed = may(.5); g = may(.6); P = {}
    if g: P["gran"] = person(R.randint(34, 52), wages=pick(WAGE) if may(.2) else 0)
    P["teen"] = person(18, student=True, parents=["gran"] if g else [], spouse="mate" if wed else None, wages=pick(WAGE) if may(.3) else 0); P["mate"] = person(18, student=True, spouse="teen" if wed else None, wages=pick(WAGE) if may(.2) else 0); P["kid0"] = person(R.randint(0, 4), ssi=may(.25), parents=["teen", "mate"])
    n = list(P); how = "one return" if wed else pick(["one return", "one return, the other parent a dependent", "two returns"]); two = [["gran"]] if g else []
    h = dict(people=P, rel={"gran": "relative"} if g else {}, returns=[*two, ["teen", "kid0"], ["mate"]] if how == "two returns" else [*two, ["teen", "mate", "kid0"]], units=None, rent=n[0], entry=pick(["none", "marks", "ids", "ids1"]), mu=False); h["law"] = lawful(h)
    if "dependent" in how: h["dep"] = "mate"
    h["group"] = ("married" if wed else "not married", how, "grandmother" if g else "no grandmother", "ids" if h["entry"].startswith("ids") else "no ids"); H.append(h)
A = run(H, "F"); table(H, A, "F", "F, two students of 18, no marital units")
print(f"SUMMARY: done after {time.time() - T0:.0f} s")
