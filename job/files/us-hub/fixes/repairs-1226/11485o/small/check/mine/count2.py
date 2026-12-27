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
print(f"SUMMARY: done after {time.time() - T0:.0f} s")
